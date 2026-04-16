"""
基于 FAISS 的向量检索相似度计算模块 - 优化版
核心原则：完全基于物料描述进行相似度匹配

优化策略：
1. 类别分组：按大类/中类/小类分层分组，只计算同类别内的相似度
2. 描述编码：仅使用物料描述进行向量编码
3. 型号代码检查：型号代码不同的物料直接排除或大幅降权
4. 规格参数检查：关键参数（电压、尺寸、浓度等）不同的降权或排除
5. 分块计算：避免 O(n²) 内存分配
"""
import numpy as np
import torch
import re
from collections import defaultdict
from src.gpu_similarity import gpu_engine, preprocess_text, extract_model_codes, has_model_code_conflict, DEVICE

# 配置
CATEGORY_PRIORITY = ['大类编码', '中类编码', '小类编码']  # 优先使用大类编码
SIMILARITY_THRESHOLD_INCREMENT = 0.05  # 每层类别相似度阈值增量
STRICT_MODE = True  # 严格模式：启用
BASE_THRESHOLD = 0.85  # 基础阈值（严格模式）
LENGTH_PENALTY_FACTOR = 0.3  # 长度差异惩罚因子


def extract_specifications(text):
    """
    从描述中提取规格参数

    Args:
        text: 描述文本

    Returns:
        specs: 字典 {参数类型：[参数值列表]}
    """
    if not text:
        return {}

    specs = {}

    # 1. 电压/电流/功率等电气参数
    elec_patterns = [
        (r'(\d+(?:\.\d+)?)\s*V(?![A-Za-z])', 'voltage'),
        (r'(\d+(?:\.\d+)?)\s*mV', 'voltage_mv'),
        (r'(\d+(?:\.\d+)?)\s*kV', 'voltage_kv'),
        (r'(\d+(?:\.\d+)?)\s*A(?![A-Za-z])', 'current'),
        (r'(\d+(?:\.\d+)?)\s*mA', 'current_ma'),
        (r'(\d+(?:\.\d+)?)\s*W(?![A-Za-z])', 'power'),
        (r'(\d+(?:\.\d+)?)\s*kW', 'power_kw'),
        (r'(\d+(?:\.\d+)?)\s*Hz', 'frequency'),
        (r'(\d+(?:\.\d+)?)\s*MPa', 'pressure'),
    ]
    for pattern, key in elec_patterns:
        matches = re.findall(pattern, text, re.I)
        if matches:
            if key not in specs:
                specs[key] = []
            specs[key].extend([float(m) for m in matches])

    # 2. 浓度/纯度/含量百分比
    percent_matches = re.findall(r'(\d+(?:\.\d+)?)\s*%', text)
    if percent_matches:
        specs['percentage'] = [float(p) for p in percent_matches]

    # 3. 温度范围
    temp_matches = re.findall(r'(\d+)\s*[-~至]\s*(\d+)\s*℃', text)
    if temp_matches:
        specs['temperature'] = [str(t) for t in temp_matches]

    # 4. 型号中的关键数字（如 SG-5, SG-6 中的 5 和 6）
    # 匹配：字母 + 连字符/空格 + 数字
    model_num_matches = re.findall(r'([A-Za-z]{2,})[-_\s]?(\d+)', text)
    if model_num_matches:
        specs['model_numbers'] = [(m[0], int(m[1])) for m in model_num_matches]

    # 5. 尺寸（长×宽×高）
    size_matches = re.findall(r'(\d+(?:\.\d+)?)\s*[×x]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?', text, re.I)
    if size_matches:
        specs['dimensions'] = [str(s) for s in size_matches]

    return specs


def has_spec_conflict(desc_a, desc_b, strict_mode=True):
    """
    检查两个描述的规格参数是否有冲突

    Args:
        desc_a: 描述 A
        desc_b: 描述 B
        strict_mode: 严格模式（参数不同直接返回冲突）

    Returns:
        tuple: (是否有冲突，冲突详情)
    """
    specs_a = extract_specifications(desc_a)
    specs_b = extract_specifications(desc_b)

    if not specs_a and not specs_b:
        return False, []

    conflicts = []

    # 检查共同的参数类型
    common_keys = set(specs_a.keys()) & set(specs_b.keys())

    for key in common_keys:
        vals_a = specs_a[key]
        vals_b = specs_b[key]

        # 型号数字差异（如 SG-5 vs SG-6）
        if key == 'model_numbers':
            # 比较同一前缀的型号数字
            prefix_nums_a = {}
            prefix_nums_b = {}
            for prefix, num in vals_a:
                prefix_nums_a.setdefault(prefix.upper(), set()).add(num)
            for prefix, num in vals_b:
                prefix_nums_b.setdefault(prefix.upper(), set()).add(num)

            for prefix in set(prefix_nums_a.keys()) & set(prefix_nums_b.keys()):
                nums_a = prefix_nums_a[prefix]
                nums_b = prefix_nums_b[prefix]
                if nums_a != nums_b:
                    # 型号数字不同
                    if strict_mode:
                        return True, [f"型号数字不同：{prefix}-{list(nums_a)} vs {prefix}-{list(nums_b)}"]
                    else:
                        conflicts.append(f"型号数字：{prefix}-{list(nums_a)} vs {prefix}-{list(nums_b)}")

        # 数值参数差异（电压、百分比等）
        elif key in ['voltage', 'voltage_mv', 'voltage_kv', 'current', 'power', 'percentage']:
            set_a = set(vals_a)
            set_b = set(vals_b)
            if set_a != set_b:
                # 关键参数：任何差异都判定为冲突（零容忍）
                if strict_mode:
                    return True, [f"{key} 不同：{vals_a} vs {vals_b}"]
                else:
                    conflicts.append(f"{key}: {vals_a} vs {vals_b}")

        # 其他参数严格比较
        else:
            if vals_a != vals_b:
                if strict_mode:
                    return True, [f"{key} 不同：{vals_a} vs {vals_b}"]
                else:
                    conflicts.append(f"{key}: {vals_a} vs {vals_b}")

    return bool(conflicts), conflicts


def get_device():
    """获取 GPU 设备"""
    if torch.cuda.is_available():
        return torch.device('cuda')
    return torch.device('cpu')


DEVICE = get_device()


def encode_to_vectors(data, desc_col='物料描述', batch_size=64, progress_callback=None):
    """
    将物料描述编码为 BERT 向量

    核心：仅使用物料描述，不使用名称
    """
    texts = []
    empty_desc_count = 0
    n = len(data)

    for idx, row in data.iterrows():
        desc = str(row.get(desc_col, '') or '')
        desc_proc = preprocess_text(desc)

        if not desc_proc:
            empty_desc_count += 1
            texts.append("空描述")
        else:
            texts.append(desc_proc)

        if progress_callback and idx % 5000 == 0:
            progress = int((idx / n) * 20)
            progress_callback(progress, 100, f"文本预处理 {idx}/{n}...")

    if empty_desc_count > 0:
        print(f"⚠️ 注意：{empty_desc_count} 个物料描述为空")

    if progress_callback:
        progress_callback(20, 100, "BERT 编码中...")

    print(f"📊 编码 {len(texts)} 个物料（仅基于描述）...")
    embeddings = gpu_engine.encode_batch(texts, batch_size=batch_size, progress_callback=progress_callback)

    if progress_callback:
        progress_callback(80, 100, "向量归一化...")

    # 归一化向量（余弦相似度）
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings_normalized = embeddings / (norms + 1e-8)

    return embeddings_normalized, texts


def group_by_category(data, category_col='小类编码'):
    """
    按类别列分组物料

    Args:
        data: DataFrame
        category_col: 类别列名（大类/中类/小类编码）

    Returns:
        groups: dict {category_code: [indices]}
    """
    groups = defaultdict(list)

    for idx, row in data.iterrows():
        cat_code = str(row.get(category_col, '') or 'unknown')
        groups[cat_code].append(idx)

    return groups


def format_material_code(code):
    """格式化物料编码，去除数字末尾的.0"""
    if not code:
        return ''
    code_str = str(code)
    # 如果是纯数字且包含.0，转换为整数
    if '.' in code_str:
        try:
            # 尝试转换为浮点数再转整数
            num = float(code)
            if num == int(num):
                return str(int(num))
            else:
                return code_str
        except ValueError:
            # 包含字母但末尾有.0 的情况（如 M001.0 -> M001）
            if code_str.endswith('.0'):
                return code_str[:-2]
            return code_str
    return code_str


def compute_chunk_similarity(embeddings, data, threshold, indices_chunk,
                             desc_col='物料描述', name_col=None):
    """
    计算指定索引范围内的相似度（分块计算）- 严格模式
    使用 GPU 加速矩阵计算

    Returns:
        results: 相似物料对列表
    """
    n = len(indices_chunk)
    if n < 2:
        return []

    results = []
    # 增大批次大小以充分利用 GPU (原 2000 → 8192)
    chunk_size = 8192

    # 名称列如果未指定，尝试自动检测
    if name_col is None:
        name_col_auto = next((col for col in ['物料名称', '物料名', 'Name'] if col in data.columns), None)
    else:
        name_col_auto = name_col

    # 提取子向量并一次性移到 GPU
    sub_emb = embeddings[indices_chunk]
    sub_emb_tensor = torch.from_numpy(sub_emb).to(DEVICE)

    print(f"    [GPU] 数据加载到 GPU: {sub_emb_tensor.device}, 形状：{sub_emb_tensor.shape}, 批次大小：{chunk_size}")

    # 预先计算所有行的 mask（用于过滤 i >= j 的情况）
    n_total = len(sub_emb)

    num_sub_chunks = (n + chunk_size - 1) // chunk_size

    # 设置 torch 为性能模式
    torch.set_float32_matmul_precision('high')

    # 统计 GPU 计算次数
    gpu_compute_count = 0

    for i in range(num_sub_chunks):
        start_i = i * chunk_size
        end_i = min((i + 1) * chunk_size, n)

        for j in range(i, num_sub_chunks):
            start_j = j * chunk_size
            end_j = min((j + 1) * chunk_size, n)

            # 使用 GPU 计算余弦相似度（矩阵乘法）- 整个批次在 GPU 上完成
            vec_i = sub_emb_tensor[start_i:end_i]  # [batch_i, 768]
            vec_j = sub_emb_tensor[start_j:end_j]  # [batch_j, 768]

            # GPU 矩阵乘法：[batch_i, 768] × [768, batch_j] = [batch_i, batch_j]
            sim_matrix_gpu = torch.mm(vec_i, vec_j.t())
            gpu_compute_count += 1

            # 同一子块时，在 GPU 上应用上三角 mask
            if i == j:
                # 在 GPU 上创建 mask
                size_i = end_i - start_i
                size_j = end_j - start_j
                mask = torch.triu(torch.ones(size_i, size_j, device=DEVICE, dtype=torch.bool), diagonal=1)
                sim_matrix_gpu = sim_matrix_gpu * mask

            # 将结果移回 CPU 并转换为 numpy
            sim_matrix = sim_matrix_gpu.cpu().numpy()

            # 找出 > 阈值的配对（使用向量化操作）
            candidates = np.argwhere(sim_matrix > threshold)

            for local_i, local_j in candidates:
                orig_i = indices_chunk[start_i + local_i]
                orig_j = indices_chunk[start_j + local_j]

                if orig_i >= orig_j:
                    continue

                row_a = data.iloc[orig_i]
                row_b = data.iloc[orig_j]

                # 获取完整的描述和名称（名称仅用于结果显示）
                desc_a = str(row_a.get(desc_col, '') or '')
                desc_b = str(row_b.get(desc_col, '') or '')
                name_a = str(row_a.get(name_col_auto, '') or '') if name_col_auto else ''
                name_b = str(row_b.get(name_col_auto, '') or '') if name_col_auto else ''

                # 检查型号代码冲突（如 K-MOD01 vs K-PW01）
                has_conflict, codes_a, codes_b = has_model_code_conflict(desc_a, desc_b)

                # 如果型号代码冲突，跳过该配对
                if has_conflict:
                    continue

                # 计算名称中的型号代码冲突（作为二次检查）
                if name_col_auto:
                    name_conflict, name_codes_a, name_codes_b = has_model_code_conflict(name_a, name_b)
                    if name_conflict:
                        continue

                # 严格模式：检查规格参数冲突（如 SG-5 vs SG-6，电压不同等）
                spec_conflict, _ = has_spec_conflict(desc_a, desc_b, strict_mode=True)
                if spec_conflict:
                    continue

                # 严格模式：应用额外惩罚
                sim_score = float(sim_matrix[local_i, local_j])

                if STRICT_MODE:
                    # 1. 描述长度差异惩罚
                    len_a, len_b = len(desc_a), len(desc_b)
                    len_ratio = min(len_a, len_b) / max(len_a, len_b, 1)
                    if len_ratio < 0.7:  # 长度差异超过 30%
                        length_penalty = LENGTH_PENALTY_FACTOR * (1 - len_ratio)
                        sim_score -= length_penalty

                    # 2. 关键词缺失检查
                    keywords_a = set(desc_a.split())
                    keywords_b = set(desc_b.split())
                    # 检查短描述是否包含长描述的核心词
                    if len(keywords_a) > 3 and len(keywords_b) > 3:
                        if not keywords_a.issubset(keywords_b) and not keywords_b.issubset(keywords_a):
                            # 有独特关键词，降低相似度
                            sim_score -= 0.1

                    # 3. 阈值提升（严格模式下要求更高）
                    effective_threshold = max(threshold, BASE_THRESHOLD)
                    if sim_score < effective_threshold:
                        continue

                results.append({
                    '物料编码 A': format_material_code(row_a.get('物料编码', '')),
                    '物料名称 A': name_a,
                    '物料描述 A': desc_a,
                    '物料编码 B': format_material_code(row_b.get('物料编码', '')),
                    '物料名称 B': name_b,
                    '物料描述 B': desc_b,
                    '相似度': round(sim_score, 4),
                    '原始相似度': round(float(sim_matrix[local_i, local_j]), 4),
                    '类别信息': f"A:{row_a.get('大类编码', '')}/{row_a.get('中类编码', '')}/{row_a.get('小类编码', '')} | B:{row_b.get('大类编码', '')}/{row_b.get('中类编码', '')}/{row_b.get('小类编码', '')}"
                })

    print(f"    [GPU] GPU 矩阵乘法次数：{gpu_compute_count}")
    return results


def run_faiss_analysis(data, threshold=0.7, desc_col='物料描述',
                       progress_callback=None, use_category_grouping=True):
    """
    FAISS 分析入口 - 类别分组优化版

    核心原则：
    1. 完全基于物料描述计算相似度
    2. 按类别层级（大类→中类→小类）分组计算，减少不必要的跨类比较

    Args:
        data: pandas DataFrame (需包含大类/中类/小类编码列)
        threshold: 相似度阈值
        desc_col: 描述列名
        progress_callback: 进度回调函数
        use_category_grouping: 是否启用类别分组

    Returns:
        results: 相似物料对列表
    """
    if progress_callback:
        progress_callback(0, 100, "开始初始化...")

    n = len(data)
    print(f"📊 总物料数：{n}")

    # 检查是否有类别列
    has_category = any(col in data.columns for col in CATEGORY_PRIORITY)
    use_category_grouping = use_category_grouping and has_category

    if use_category_grouping:
        print(f"📊 启用类别分组优化...")
        # 检测可用的类别列
        available_cats = [col for col in CATEGORY_PRIORITY if col in data.columns]
        print(f"📊 可用类别列：{available_cats}")

    # 阶段 1: BERT 编码 (0-80%) - 仅基于描述
    embeddings, texts = encode_to_vectors(data, desc_col, progress_callback=progress_callback)

    # 阶段 2: 按类别分组
    if progress_callback:
        progress_callback(80, 100, "按类别分组...")

    if use_category_grouping:
        # 使用最细粒度的类别列进行分组
        best_cat = available_cats[0] if available_cats else None
        if best_cat:
            groups = group_by_category(data, best_cat)
            print(f"📊 按 {best_cat} 分组，共 {len(groups)} 个类别:")
            # 显示前 10 个大组
            sorted_groups = sorted(groups.items(), key=lambda x: -len(x[1]))[:10]
            for cat_code, indices in sorted_groups:
                # 获取类别名称
                cat_name = data.iloc[indices[0]].get(best_cat.replace('编码', '名称'), '')
                print(f"   - {cat_code} ({cat_name}): {len(indices)} 条")
            if len(groups) > 10:
                print(f"   ... 还有 {len(groups) - 10} 个类别")
        else:
            groups = {'all': list(range(n))}
    else:
        groups = {'all': list(range(n))}

    # 阶段 3: 分组计算相似度 (80-100%)
    results = []
    total_pairs = 0
    group_num = 0

    for cat_code, indices in groups.items():
        if len(indices) < 2:
            continue

        group_num += 1
        if progress_callback and group_num % 10 == 0:
            progress = 85 + int((group_num / len(groups)) * 15)
            progress_callback(progress, 100, f"计算类别 {group_num}/{len(groups)}...")

        group_results = compute_chunk_similarity(
            embeddings, data, threshold, indices, desc_col
        )
        results.extend(group_results)
        total_pairs += len(indices) * (len(indices) - 1) // 2

    print(f"✅ 找到 {len(results)} 对相似物料")
    print(f"📊 实际计算配对数：{total_pairs:,}（优化后）")
    print(f"📊 原始配对数：{n * (n - 1) // 2:,}（全量）")
    if n * (n - 1) // 2 > 0:
        print(f"📊 优化比例：{100 * total_pairs / (n * (n - 1) // 2):.2f}%")

    if progress_callback:
        progress_callback(100, 100, "完成!")

    return results
