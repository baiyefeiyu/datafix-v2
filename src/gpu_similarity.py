"""
优化的物料相似度计算模块
最大化利用 NVIDIA RTX 3060 12GB GPU
"""
import torch
import numpy as np
import jieba
import re
import os
import yaml

# ==================== 配置加载 ====================
def load_similarity_config():
    """加载相似度计算规则配置"""
    config_paths = [
        'config/similarity_rules.yaml',
        os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config/similarity_rules.yaml')
    ]
    for path in config_paths:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
    # 默认配置
    return {
        'key_difference_penalties': {
            'different_model_code': 0.2,
            'same_series_different_model': 0.5,
            'partial_code_difference': 0.6,
            'size_mismatch': 0.4,
            'concentration_mismatch': 0.5
        },
        # 混合判断配置
        'hybrid_judgment': {
            # 名称语义相似度阈值（低于此值认为名称差异大）
            'name_similarity_threshold': 0.65,
            # 规则 + 模型混合判断启用
            'enabled': True
        }
    }

# 加载配置
SIMILARITY_CONFIG = load_similarity_config()

# ==================== GPU 配置 ====================
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

def get_device():
    """获取最佳可用设备"""
    if torch.cuda.is_available():
        return torch.device('cuda')
    return torch.device('cpu')

DEVICE = get_device()

# ==================== 模型管理器 ====================
class GPUSimilarityEngine:
    """
    GPU 加速相似度计算引擎
    针对 RTX 3060 12GB 优化
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.model_name = 'bert-base-chinese'
        self.batch_size = 256  # 增大批次大小，充分利用 RTX 3060 12GB
        self.max_length = 128
        self._tokenizer = None
        self._model = None
        self._initialized = True

    def load_model(self, model_name=None):
        """懒加载模型到 GPU"""
        if self._model is not None:
            return

        if model_name:
            self.model_name = model_name

        print(f"📥 加载模型：{self.model_name}")
        from transformers import AutoTokenizer, AutoModel

        self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self._model = AutoModel.from_pretrained(self.model_name)
        self._model = self._model.to(DEVICE)
        self._model.eval()

        # 显示 GPU 信息
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            total_mem = torch.cuda.get_device_properties(0).total_memory / 1024**3
            print(f"✓ 模型已加载到 GPU: {gpu_name} ({total_mem:.1f} GB)")

    @property
    def tokenizer(self):
        if self._tokenizer is None:
            self.load_model()
        return self._tokenizer

    @property
    def model(self):
        if self._model is None:
            self.load_model()
        return self._model

    @torch.inference_mode()
    def encode_batch(self, texts, batch_size=None, progress_callback=None):
        """
        批量编码文本

        Args:
            texts: 文本列表
            batch_size: 批次大小，默认使用 RTX 3060 优化的 256
            progress_callback: 进度回调函数 (current, total, message)

        Returns:
            embeddings: numpy 数组 [len(texts), 768]
        """
        import gc

        if batch_size is None:
            batch_size = self.batch_size

        self.load_model()

        # 确保模型在正确的设备上
        device = next(self.model.parameters()).device

        print(f"🚀 [GPU] BERT 编码启动：{len(texts)} 条文本，batch_size={batch_size}, 设备={device}")

        # 设置 torch 为性能模式
        torch.set_float32_matmul_precision('high')

        all_embeddings = []
        total_batches = (len(texts) + batch_size - 1) // batch_size

        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            batch_num = i // batch_size + 1

            inputs = self.tokenizer(
                batch_texts,
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="pt"
            )

            # 确保所有输入 tensors 在模型所在的设备上
            for key in inputs:
                inputs[key] = inputs[key].to(device)

            outputs = self.model(**inputs)
            cls_embeddings = outputs.last_hidden_state[:, 0, :]
            all_embeddings.append(cls_embeddings.detach().cpu().numpy())

            # 及时释放显存
            del inputs
            del outputs
            if batch_num % 10 == 0:
                torch.cuda.empty_cache()

            # 更新进度
            if progress_callback and batch_num % 10 == 0:
                progress = int((batch_num / total_batches) * 70) + 20  # 编码阶段占 20%-90%
                progress_callback(progress, 100, f"BERT 编码 {batch_num}/{total_batches}...")

        print(f"✅ [GPU] BERT 编码完成：{len(texts)} 条 → {len(all_embeddings)} 批次")
        return np.vstack(all_embeddings)

    def compute_similarity_matrix(self, data, desc_col='物料长描述', name_col='物料名称'):
        """
        计算所有物料的相似度矩阵（GPU 加速）

        Args:
            data: pandas DataFrame
            desc_col: 描述列名
            name_col: 名称列名（仅用于日志，不参与计算）

        Returns:
            similarity_matrix: n x n 相似度矩阵
            texts: 原始文本列表
        """
        # 准备文本 - 只使用物料描述，不使用名称
        texts = []
        empty_desc_count = 0
        for idx, row in data.iterrows():
            desc = str(row.get(desc_col, '') or '')
            # 只处理描述，名称不参与
            desc_proc = preprocess_text(desc)

            if not desc_proc:
                empty_desc_count += 1

            texts.append(desc_proc if desc_proc else "空描述")

        if empty_desc_count > 0:
            print(f"⚠️ 注意：{empty_desc_count} 个物料描述为空")

        print(f"📊 编码 {len(texts)} 个物料（仅基于描述）...")
        embeddings = self.encode_batch(texts)

        # GPU 计算相似度矩阵
        print("🚀 [GPU] 计算相似度矩阵...")
        import time
        start = time.time()

        # 将 embeddings 转换为 torch tensor 并移到 GPU
        embeddings_tensor = torch.from_numpy(embeddings).to(DEVICE)

        # 设置 TF32 精度模式
        torch.set_float32_matmul_precision('high')

        # GPU 矩阵乘法计算余弦相似度（向量已归一化）
        sim_matrix_gpu = torch.mm(embeddings_tensor, embeddings_tensor.t())
        similarity_matrix = sim_matrix_gpu.cpu().numpy()

        elapsed = time.time() - start
        print(f"✅ [GPU] 相似度矩阵计算完成：耗时{elapsed:.3f}秒")

        return similarity_matrix, texts

    def find_similar_pairs(self, data, threshold=0.7, desc_col='物料长描述', name_col='物料名称'):
        """
        查找相似度超过阈值的物料对

        Args:
            data: pandas DataFrame
            threshold: 相似度阈值
            desc_col: 描述列名
            name_col: 名称列名

        Returns:
            results: 列表 [(row_i, row_j, similarity)]
        """
        sim_matrix, texts = self.compute_similarity_matrix(data, desc_col, name_col)

        results = []
        n = len(data)
        for i in range(n):
            for j in range(i + 1, n):
                if sim_matrix[i][j] >= threshold:
                    results.append({
                        'index_a': i,
                        'index_b': j,
                        'name_a': data.iloc[i].get(name_col, ''),
                        'name_b': data.iloc[j].get(name_col, ''),
                        'desc_a': data.iloc[i].get(desc_col, ''),
                        'desc_b': data.iloc[j].get(desc_col, ''),
                        'similarity': sim_matrix[i][j]
                    })

        # 按相似度降序排序
        results.sort(key=lambda x: x['similarity'], reverse=True)
        return results


def encode_to_vectors_gpu(texts, batch_size=None, progress_callback=None):
    """
    独立的 GPU 编码函数（供 main_pro.py 使用）

    Args:
        texts: 文本列表
        batch_size: 批次大小
        progress_callback: 进度回调

    Returns:
        embeddings: numpy 数组 [len(texts), 768] (已归一化，可用于矩阵乘法计算余弦相似度)
        texts: 原始文本列表
    """
    import gc

    if batch_size is None:
        batch_size = gpu_engine.batch_size

    gpu_engine.load_model()
    device = next(gpu_engine.model.parameters()).device

    print(f"🚀 [GPU] BERT 编码启动：{len(texts)} 条文本，batch_size={batch_size}, 设备={device}")

    # 设置 torch 为性能模式
    torch.set_float32_matmul_precision('high')

    all_embeddings = []
    total_batches = (len(texts) + batch_size - 1) // batch_size

    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i:i + batch_size]
        batch_num = i // batch_size + 1

        inputs = gpu_engine.tokenizer(
            batch_texts,
            padding=True,
            truncation=True,
            max_length=gpu_engine.max_length,
            return_tensors="pt"
        )

        # 确保所有输入张量都在同一设备上
        for key in inputs:
            inputs[key] = inputs[key].to(device)

        # 使用 inference_mode 节省显存
        with torch.inference_mode():
            outputs = gpu_engine.model(**inputs)
            cls_embeddings = outputs.last_hidden_state[:, 0, :]
            # 立即移到 CPU 并转为 numpy，避免设备不一致
            all_embeddings.append(cls_embeddings.detach().cpu().numpy())

        # 及时释放 GPU 显存
        del inputs
        del outputs
        if batch_num % 10 == 0:
            torch.cuda.empty_cache()
            gc.collect()

        if progress_callback and batch_num % 10 == 0:
            progress = 0.1 + int((batch_num / total_batches) * 30)  # 10% -> 40%
            progress_callback(progress, 100, f"BERT 编码 {batch_num}/{total_batches}...")

    # 合并 embeddings
    embeddings = np.vstack(all_embeddings)

    # 清空显存
    del all_embeddings
    torch.cuda.empty_cache()
    gc.collect()

    # 归一化向量（L2 归一化，使模长为 1，这样矩阵乘法就是余弦相似度）
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings_normalized = embeddings / (norms + 1e-8)

    print(f"✅ [GPU] BERT 编码完成：{len(texts)} 条，向量已归一化")
    return embeddings_normalized, texts


def get_gpu_info():
    """获取 GPU 信息"""
    if not torch.cuda.is_available():
        return "CUDA 不可用"

    info = []
    info.append(f"GPU: {torch.cuda.get_device_name(0)}")
    info.append(f"CUDA: {torch.version.cuda}")
    total_mem = torch.cuda.get_device_properties(0).total_memory / 1024**3
    info.append(f"显存：{total_mem:.2f} GB")

    allocated = torch.cuda.memory_allocated(0) / 1024**3
    reserved = torch.cuda.memory_reserved(0) / 1024**3
    info.append(f"已分配：{allocated:.2f} GB")
    info.append(f"已缓存：{reserved:.2f} GB")

    return "\n".join(info)


# ==================== 文本预处理 ====================
def preprocess_text(text):
    """文本预处理函数"""
    if text is None or text == '':
        return ''

    text = str(text)

    # 处理数字与单位之间的多余点号
    text = re.sub(r'(\d)\.+(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)
    text = re.sub(r'(\d)\.{2,}(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)

    # 保留英文字母代码（如 CNP、BNP、MOD01、PW01 等），不拆分
    # 将连续的英文字母和数字组合作为一个整体保留
    text = re.sub(r'([A-Za-z]{2,}\d*)', r' \1 ', text)

    # 单独保留字母 - 数字混合代码（如 K-MOD01 -> K MOD01）
    text = re.sub(r'([A-Za-z])-(?=[A-Za-z]*\d)', r'\1 ', text)

    # 中文分词
    words = jieba.lcut(text)

    # 去除停用词
    stopwords = {'的', '和', '与', '及', '在', '是', '有', '为', '中', '等', '之', '上', '下', '内', '外',
                 ' ', '', '-', '_', '—', '－', ' ', '模块', '型', '级', '度', '用', '质量', '标准', '符合', '工业', '民用'}
    filtered_words = [word.strip() for word in words if word.strip() not in stopwords]

    return ' '.join(filtered_words)


def extract_model_codes(text):
    """
    从文本中提取型号代码（关键差异标识）

    Args:
        text: 原始文本

    Returns:
        set: 型号代码集合，如 {'K-MOD01', 'SG-5', 'LC1D09', 'Q55K1G2', '0P320-A'} 等
    """
    if not text:
        return set()

    text = str(text)
    codes = set()

    # 行业术语/通用词过滤列表（不视为型号）
    GENERIC_TERMS = {
        'IGBT', 'MOS', 'CPU', 'GPU', 'PLC', 'LED', 'LCD', 'USB', 'HDMI',
        'AC', 'DC', 'PC', 'ABS', 'PVC', 'PP', 'PE', 'PTFE', 'FRP',
        'IP', 'CE', 'ROHS', 'ISO', 'GB', 'DIN', 'JIS', 'ANSI',
        'NO', 'NC', 'COM', 'PWM', 'DCS', 'SCADA', 'HMI',
    }

    # 品牌别名映射（统一不同写法的品牌名）
    BRAND_ALIASES = {
        # 中文名 -> 标准化名称（保留中文，便于识别）
        '华为': '华为',
        'HUAWEI': '华为',
        '华为技术': '华为',

        '中兴': '中兴',
        'ZTE': '中兴',

        '小米': '小米',
        'MI': '小米',
        '红米': '小米',
        'REDMI': '小米',

        '苹果': '苹果',
        'APPLE': '苹果',
        'IPHONE': '苹果',
        'IPAD': '苹果',

        '三星': '三星',
        'SAMSUNG': '三星',
        'GALAXY': '三星',

        '西门子': '西门子',
        'SIEMENS': '西门子',

        '施耐德': '施耐德',
        'SCHNEIDER': '施耐德',
        'TELEMECANIQUE': '施耐德',  # 施耐德旗下品牌

        '欧姆龙': '欧姆龙',
        'OMRON': '欧姆龙',

        'ABB': 'ABB',

        '三菱': '三菱',
        'MITSUBISHI': '三菱',

        '松下': '松下',
        'PANASONIC': '松下',

        '索尼': '索尼',
        'SONY': '索尼',

        'LG': 'LG',

        '海尔': '海尔',
        'HAIER': '海尔',

        '美的': '美的',
        'MIDEA': '美的',

        '格力': '格力',
        'GREE': '格力',

        '海康威视': '海康威视',
        'HIKVISION': '海康威视',

        '大华': '大华',
        'DAHUA': '大华',

        '联想': '联想',
        'LENOVO': '联想',
        'THINKPAD': '联想',

        '戴尔': '戴尔',
        'DELL': '戴尔',

        '惠普': '惠普',
        'HP': '惠普',

        '华硕': '华硕',
        'ASUS': '华硕',

        '宏碁': '宏碁',
        'ACER': '宏碁',

        '微软': '微软',
        'MICROSOFT': '微软',

        '英特尔': '英特尔',
        'INTEL': '英特尔',
        '酷睿': '英特尔',
        'CORE': '英特尔',

        'AMD': 'AMD',

        '英伟达': '英伟达',
        'NVIDIA': '英伟达',
        'GEFORCE': '英伟达',

        '霍尼韦尔': '霍尼韦尔',
        'HONEYWELL': '霍尼韦尔',

        '博世': '博世',
        'BOSCH': '博世',

        '菲尼克斯': '菲尼克斯',
        'PHOENIX': '菲尼克斯',

        '研华': '研华',
        'ADVANTECH': '研华',
    }

    # 匹配模式 1：字母 + 连字符 + 字母数字组合（如 K-MOD01, SG-5, BNP-10, CJ1W-PH41U）
    pattern1 = re.findall(r'([A-Za-z]+-[A-Za-z0-9]+)', text)
    codes.update(pattern1)

    # 匹配模式 2：数字开头型号（如 0P320-A, 0P320A, 72MM）
    # 格式：数字 + 字母数字混合 + 可选连字符后缀
    # 先匹配带连字符的完整格式
    pattern2a = re.findall(r'(\d+[A-Z0-9]*-[A-Z0-9]+)', text.upper())
    codes.update(pattern2a)
    # 再匹配不带连字符的格式（但至少 3 个字符）
    pattern2b = re.findall(r'(\d+[A-Z0-9]{2,})(?:\s|$|/)', text.upper())
    codes.update(pattern2b)

    # 匹配模式 3：字母 + 数字 + 字母 + 数字（如 LC1D09, MY2N-D2, Q55K1G2）
    pattern3 = re.findall(r'([A-Z]\d+[A-Z]+\d*[A-Z]*\d*)', text.upper())
    codes.update(pattern3)

    # 匹配模式 4：字母 + 数字（至少 2 字母 +2 数字，如 SG05, MOD01）
    pattern4 = re.findall(r'([A-Z]{2,}\d{2,})', text.upper())
    codes.update(pattern4)

    # 匹配模式 5：斜杠后的型号（如 SKKT106/18E 中的 18E）
    pattern5 = re.findall(r'/([A-Z0-9]+)', text.upper())
    codes.update(pattern5)

    # 匹配模式 6：纯数字 + 字母后缀（如 30M, 60M 长度规格）
    pattern6 = re.findall(r'(\d+[A-Z]{1,2})(?:\s|$)', text.upper())
    codes.update(pattern6)

    # 匹配模式 7：下划线分隔的型号（如 ZH_IGBT_R21）
    pattern7 = re.findall(r'([A-Z]+_[A-Z0-9]+(?:_[A-Z0-9]+)*)', text.upper())
    codes.update(pattern7)

    # 匹配模式 8：单字母 + 多位数字（如 T9432, D11）
    pattern8 = re.findall(r'\b([A-Z]\d{2,})\b', text.upper())
    codes.update(pattern8)

    # 匹配模式 9：纯字母型号（至少 3 字母，如 DVI）
    # 需要过滤掉行业术语
    pattern9 = re.findall(r'\b([A-Z]{3,})\b', text.upper())
    for code in pattern9:
        if code not in GENERIC_TERMS:
            # 如果是品牌别名，转换为标准化名称
            if code in BRAND_ALIASES:
                codes.add(BRAND_ALIASES[code])
            else:
                codes.add(code)

    # 提取中文品牌名并标准化
    for cn_brand, std_brand in BRAND_ALIASES.items():
        if cn_brand in text:
            codes.add(std_brand)

    return codes


def has_model_code_conflict(text_a, text_b):
    """
    检查两个文本的型号代码是否有冲突

    核心逻辑：
    1. 提取连字符后的完整型号（如 CJ1W-PH41U 中的 PH41U）
    2. 比较型号部分，不同则判定为冲突
    3. 处理多重连字符情况（如 MR-J4-10A 中的 J4-10A）
    4. 处理无连字符但末尾数字不同情况（如 LC1D09 vs LC1D18）
    5. 处理连字符前后都有字母数字的情况（如 MY2N-D2 vs MY4N-D2）
    6. 处理系列相同但型号不同情况（如 LC1D09 vs LC1E09）
    7. 处理斜杠后规格不同（如 SKKT106/18E vs SKKT106/16E）
    8. 处理末尾字母不同（如 QS18VN6D vs QS18VN6LP）
    9. 处理长度规格不同（如 30M vs 60M）
    10. 处理相似系列名（如 CK1W vs CJ1W）
    11. 处理品牌不同情况（如 华为 vs 中兴，施耐德 vs 欧姆龙）

    Args:
        text_a: 文本 A
        text_b: 文本 B

    Returns:
        tuple: (是否有冲突，代码集合 A, 代码集合 B)
    """
    import re

    codes_a = extract_model_codes(text_a)
    codes_b = extract_model_codes(text_b)

    if not codes_a and not codes_b:
        return False, codes_a, codes_b

    # 定义常见品牌列表（用于品牌冲突检测）
    BRAND_NAMES = {
        '华为', '中兴', '小米', '苹果', '三星', '西门子', '施耐德', '欧姆龙',
        'ABB', '三菱', '松下', '索尼', 'LG', '海尔', '美的', '格力',
        '海康威视', '大华', '联想', '戴尔', '惠普', '华硕', '宏碁',
        '微软', '英特尔', 'AMD', '英伟达', '霍尼韦尔', '博世', '菲尼克斯', '研华'
    }

    # 检查品牌冲突：如果都有品牌但品牌不同，判定为冲突
    brands_a = codes_a & BRAND_NAMES
    brands_b = codes_b & BRAND_NAMES
    if brands_a and brands_b and brands_a != brands_b:
        return True, brands_a, brands_b

    # 1. 如果都有型号代码但完全不同，认为有关键差异
    if codes_a and codes_b and codes_a.isdisjoint(codes_b):
        return True, codes_a, codes_b

    # 2. 提取连字符后的完整型号（最关键的区分标识）
    full_model_a = set(re.findall(r'-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)', str(text_a)))
    full_model_b = set(re.findall(r'-([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)', str(text_b)))

    if full_model_a and full_model_b and full_model_a.isdisjoint(full_model_b):
        return True, full_model_a, full_model_b

    # 3. 检查斜杠后的规格（如 SKKT106/18E vs SKKT106/16E）
    slash_specs_a = set(re.findall(r'/([A-Z0-9]+)', str(text_a).upper()))
    slash_specs_b = set(re.findall(r'/([A-Z0-9]+)', str(text_b).upper()))
    if slash_specs_a and slash_specs_b and slash_specs_a != slash_specs_b:
        return True, slash_specs_a, slash_specs_b

    # 4. 检查长度规格（如 30M vs 60M）
    length_specs_a = set(re.findall(r'(\d+)M(?:\s|$)', str(text_a).upper()))
    length_specs_b = set(re.findall(r'(\d+)M(?:\s|$)', str(text_b).upper()))
    if length_specs_a and length_specs_b and length_specs_a != length_specs_b:
        return True, {f"{a}M" for a in length_specs_a}, {f"{b}M" for b in length_specs_b}

    # 5. 检查完整型号代码（如 LC1D09 vs LC1E09）
    full_codes_a = set(re.findall(r'([A-Z]{2,}\d+[A-Z]+\d+)', str(text_a).upper()))
    full_codes_b = set(re.findall(r'([A-Z]{2,}\d+[A-Z]+\d+)', str(text_b).upper()))

    if full_codes_a and full_codes_b:
        if full_codes_a.isdisjoint(full_codes_b):
            prefix_a = set(re.match(r'^([A-Z]+)', c).group(1) for c in full_codes_a if re.match(r'^([A-Z]+)', c))
            prefix_b = set(re.match(r'^([A-Z]+)', c).group(1) for c in full_codes_b if re.match(r'^([A-Z]+)', c))
            if prefix_a & prefix_b and full_codes_a != full_codes_b:
                return True, full_codes_a, full_codes_b

    # 6. 处理相似系列名（如 CK1W-OD203 vs CJ1W-OD203）
    # 提取系列前缀（如 CK1W, CJ1W）- 格式：字母 + 数字 + 可选字母 + 连字符
    series_a = set(re.findall(r'\b([A-Z]{1,2}\d+[A-Z]*)\b(?=-)', str(text_a).upper()))
    series_b = set(re.findall(r'\b([A-Z]{1,2}\d+[A-Z]*)\b(?=-)', str(text_b).upper()))

    # 如果没有找到，尝试不带连字符的格式
    if not series_a:
        series_a = set(re.findall(r'\b([A-Z]{2,}\d+[A-Z]*)\b', str(text_a).upper()))
    if not series_b:
        series_b = set(re.findall(r'\b([A-Z]{2,}\d+[A-Z]*)\b', str(text_b).upper()))

    if series_a and series_b and series_a != series_b:
        # 检查是否有共同前缀但型号不同（如 CK1W vs CJ1W）
        for sa in series_a:
            for sb in series_b:
                # 长度相同或相差 1，且只有 1 个字符不同
                if abs(len(sa) - len(sb)) <= 1:
                    min_len = min(len(sa), len(sb))
                    diff_count = sum(1 for i in range(min_len) if sa[i] != sb[i])
                    # 如果只有 1 个字符不同，判定为相似系列但不同型号
                    if diff_count == 1:
                        return True, {sa}, {sb}
                # 完全不同的系列名
                elif sa[:2] == sb[:2] and len(sa) >= 3 and len(sb) >= 3:
                    # 前两个字母相同但整体不同，可能是不同系列
                    if sa != sb:
                        return True, {sa}, {sb}

    # 7. 处理末尾字母不同（如 QS18VN6D vs QS18VN6LP）
    # 提取长型号代码（至少 6 个字符）
    long_codes_a = [c for c in codes_a if len(c) >= 6]
    long_codes_b = [c for c in codes_b if len(c) >= 6]
    if long_codes_a and long_codes_b:
        for ca in long_codes_a:
            for cb in long_codes_b:
                # 如果前缀大部分相同但末尾不同
                min_len = min(len(ca), len(cb))
                if min_len >= 5:
                    prefix_match = sum(1 for a, b in zip(ca[:min_len], cb[:min_len]) if a == b)
                    if prefix_match >= min_len - 1 and ca != cb:
                        return True, {ca}, {cb}

    # 8. 处理无连字符但末尾数字不同的情况（如 LC1D09 vs LC1D18）
    model_nums_a = re.findall(r'([A-Z]+\d+[A-Z]*\d*)', str(text_a).upper())
    model_nums_b = re.findall(r'([A-Z]+\d+[A-Z]*\d*)', str(text_b).upper())

    if model_nums_a and model_nums_b:
        for ma in model_nums_a:
            for mb in model_nums_b:
                prefix_a_match = re.match(r'^([A-Z]+\d*[A-Z]*)', ma)
                prefix_b_match = re.match(r'^([A-Z]+\d*[A-Z]*)', mb)
                suffix_a_match = re.search(r'(\d+)$', ma)
                suffix_b_match = re.search(r'(\d+)$', mb)

                if prefix_a_match and prefix_b_match and suffix_a_match and suffix_b_match:
                    prefix_a = prefix_a_match.group(1)
                    prefix_b = prefix_b_match.group(1)
                    suffix_a = suffix_a_match.group(1)
                    suffix_b = suffix_b_match.group(1)

                    if prefix_a == prefix_b or prefix_a.startswith(prefix_b) or prefix_b.startswith(prefix_a):
                        if suffix_a != suffix_b:
                            return True, {ma}, {mb}

    # 9. 处理连字符前后都有字母数字的情况（如 MY2N-D2 vs MY4N-D2）
    hyphen_pattern_a = re.findall(r'([A-Z]+)(\d+)([A-Z]*)-([A-Z]+\d*)', str(text_a).upper())
    hyphen_pattern_b = re.findall(r'([A-Z]+)(\d+)([A-Z]*)-([A-Z]+\d*)', str(text_b).upper())

    if hyphen_pattern_a and hyphen_pattern_b:
        for (pre_a, num_a, mid_a, post_a) in hyphen_pattern_a:
            for (pre_b, num_b, mid_b, post_b) in hyphen_pattern_b:
                if pre_a == pre_b and mid_a == mid_b and post_a == post_b:
                    if num_a != num_b:
                        return True, {f"{pre_a}{num_a}{mid_a}-{post_a}"}, {f"{pre_b}{num_b}{mid_b}-{post_b}"}

    return False, codes_a, codes_b


# ==================== 产品类型识别 ====================
# 通用产品类型识别框架 - 基于核心类别词 + 排除规则
# =========================================

# 核心产品词语义相似度缓存（避免重复计算）
_CORE_WORD_SIM_CACHE = {}

# 常见核心产品词库（按产品尾缀分类）
# 同一行的词被认为是同类产品
PRODUCT_WORD_GROUPS = [
    # 胶类
    ['胶', '胶水', '粘合剂', '密封胶', '堵漏胶'],
    # 胶带类
    ['胶带', '胶粘带'],
    # 布类
    ['布', '硅胶布', '玻纤布', '纤维布'],
    # 带类（非胶带）
    ['自融带', '密封带', '堵漏带'],
    # 纤维线材类
    ['线', '纤维', '纱线', '丙纶', '涤纶', '锦纶', '腈纶', '维纶', '丝'],
    # 管材型材类
    ['管', '管材', '棒', '棒材', '型材'],
    # 容器托盘类
    ['托盘', '栈板', '桶', '瓶', '罐'],
    # 化学剂类（粉末/液体助剂）
    ['剂', '引发剂', '固化剂', '催化剂', '助剂'],
    # 化学液体类（溶液/清洗类）
    ['溶液', '氨水', '冷却液', '清洗液'],
    # 油类
    ['油', '润滑油', '液压油'],
    # 气体类
    ['气', '气体'],
]

# 预定义的核心词语义相似度（避免运行时计算）
# 格式：(核心词 A, 核心词 B): 相似度
PREDEFINED_SIMILARITY = {
    ('管', '管材'): 0.9,
    ('棒', '棒材'): 0.9,
    ('线', '纤维'): 0.7,  #  borderline，但通常可认为是同类
    ('剂', '引发剂'): 0.8,
    ('剂', '固化剂'): 0.8,
    ('剂', '催化剂'): 0.8,
    ('油', '润滑油'): 0.9,
    ('油', '液压油'): 0.85,
}

# 产品类型（用于兼容原有逻辑）
PRODUCT_CATEGORIES = {
    '布类': {'core': ['布'], 'exclude': ['胶带', '自融带', '密封带'], 'priority': 1},
    '胶带类': {'core': ['胶带', '胶粘带'], 'exclude': [], 'priority': 2},
    '自融带类': {'core': ['自融', '密封带', '堵漏带'], 'exclude': ['胶带'], 'priority': 3},
    '托盘类': {'core': ['托盘', '栈板'], 'exclude': [], 'priority': 4},
    '纤维线类': {'core': ['丙纶', '涤纶', '锦纶', '腈纶', '维纶', '纱线', '线', '纤维'], 'exclude': ['胶带', '布'], 'priority': 5},
    '化学品': {
        'core': ['引发剂', '固化剂', '催化剂', '助剂', '氨水', '溶液', '润滑油', '液压油', '冷却液'],
        'exclude': ['胶', '线', '布'],
        'priority': 6
    },
    '型材类': {'core': ['型材', '管材', '棒材', '管', '棒'], 'exclude': ['胶'], 'priority': 7},
    '胶类': {'core': ['胶'], 'exclude': ['胶带', '胶粘带', '布', '自融', '管', '棒', '型材', '纤维', '线'], 'priority': 8},
}


def extract_core_product_word(name):
    """
    从物料名称中提取核心产品词

    策略：从后往前匹配已知产品词
    - 优先匹配完整产品词（如'引发剂'、'丙纶线'）
    - 无匹配时，返回最后 1-2 个字作为核心词

    Args:
        name: 物料名称

    Returns:
        核心产品词
    """
    if not name:
        return ''

    # flatten 所有已知产品词
    known_words = set()
    for group in PRODUCT_WORD_GROUPS:
        for word in group:
            known_words.add(word)

    # 从后往前匹配（优先匹配长词）
    for length in range(5, 1, -1):  # 从 5 个字到 2 个字
        for i in range(len(name) - length + 1):
            word = name[i:i+length]
            if word in known_words:
                return word

    # 无匹配时，尝试从后往前提取有意义的词
    # 中文产品名通常是：修饰词 + 核心词（核心词在后）
    # 检查最后一个字是否是常见产品尾缀
    suffix_chars = ['剂', '胶', '带', '布', '线', '管', '棒', '材', '油', '液', '水', '气', '盘']
    if name[-1] in suffix_chars:
        return name[-1]

    # 否则返回最后 2 个字
    if len(name) >= 2:
        return name[-2:]
    return name


def is_same_core_product(name_a, name_b, use_model=True):
    """
    判断两个物料名称的核心产品词是否相同/同类

    策略：
    1. 提取核心产品词
    2. 核心词完全相同 → 同类
    3. 核心词在同一组 → 同类
    4. 查预定义相似度表 → 同类
    5. 最后才调用模型计算语义相似度（可选）

    Args:
        name_a: 物料 A 名称
        name_b: 物料 B 名称
        use_model: 是否使用模型计算语义相似度（批量分析时建议关闭）

    Returns:
        (is_same, core_a, core_b) 是否同类，核心词 A，核心词 B
    """
    core_a = extract_core_product_word(name_a)
    core_b = extract_core_product_word(name_b)

    if not core_a or not core_b:
        return (True, core_a, core_b)  # 无法提取时，不判定为不同

    # 完全相同
    if core_a == core_b:
        return (True, core_a, core_b)

    # 检查是否在同一组（同类产品）
    for group in PRODUCT_WORD_GROUPS:
        if core_a in group and core_b in group:
            return (True, core_a, core_b)

    # 查预定义相似度表
    sim_key = tuple(sorted([core_a, core_b]))
    if sim_key in PREDEFINED_SIMILARITY:
        if PREDEFINED_SIMILARITY[sim_key] >= 0.75:
            return (True, core_a, core_b)
        else:
            return (False, core_a, core_b)

    # 只有在 use_model=True 时才调用模型
    if use_model:
        cache_key = sim_key
        if cache_key in _CORE_WORD_SIM_CACHE:
            name_sim = _CORE_WORD_SIM_CACHE[cache_key]
        else:
            try:
                name_sim = calculate_name_similarity(core_a, core_b)
                _CORE_WORD_SIM_CACHE[cache_key] = name_sim
            except Exception:
                name_sim = 0.0

        if name_sim >= 0.75:  # 语义相似度高 → 认为是同类
            return (True, core_a, core_b)

    # 不同类产品（或无法判断）
    return (False, core_a, core_b)


def identify_product_type(text):
    """
    通用产品类型识别函数

    算法逻辑：
    1. 提取所有命中产品类型核心词的候选类型
    2. 根据排除规则过滤（如果文本包含某类型的排除词，则排除该类型）
    3. 按优先级排序，返回优先级最高的类型
    4. 如果没有命中任何类型，返回 None

    Args:
        text: 物料文本（名称 + 描述）

    Returns:
        产品类型字符串，如 '胶带类'、'布类'、'化学品' 等，无匹配返回 None
    """
    if not text:
        return None

    # 1. 找出所有命中核心词的候选类型
    candidates = []
    for category, rules in PRODUCT_CATEGORIES.items():
        core_matched = any(core_word in text for core_word in rules['core'])
        if core_matched:
            candidates.append(category)

    if not candidates:
        return None

    # 2. 根据排除规则过滤
    valid_candidates = []
    for category in candidates:
        rules = PRODUCT_CATEGORIES[category]
        # 检查是否有排除词命中
        excluded = any(exclude_word in text for exclude_word in rules['exclude'])
        if not excluded:
            valid_candidates.append(category)

    # 3. 如果都被排除了，使用原始候选（避免过度排除）
    if not valid_candidates:
        valid_candidates = candidates

    # 4. 按优先级排序，返回优先级最高的
    valid_candidates.sort(key=lambda c: PRODUCT_CATEGORIES[c]['priority'])
    return valid_candidates[0]


def calculate_name_similarity(name_a, name_b):
    """
    计算两个物料名称的语义相似度（使用 BERT 模型）

    Args:
        name_a: 物料 A 名称
        name_b: 物料 B 名称

    Returns:
        相似度分数 (0-1)
    """
    if not name_a or not name_b:
        return 0.0

    # 预处理
    name_a_proc = preprocess_text(name_a)
    name_b_proc = preprocess_text(name_b)

    if not name_a_proc or not name_b_proc:
        return 0.0

    # 使用 BERT 模型计算语义相似度
    try:
        gpu_engine.load_model()
        embeddings = gpu_engine.encode_batch([name_a_proc, name_b_proc])
        similarity = cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]
        return float(similarity)
    except Exception as e:
        # 如果 GPU 计算失败，返回默认相似度 0.5（不惩罚）
        print(f"名称相似度计算失败：{e}")
        return 0.5


def is_same_product_category(name_a, name_b, desc_a='', desc_b=''):
    """
    混合方案：判断两个物料是否属于同类产品

    算法流程：
    1. 首先用规则判断产品类型
    2. 规则判断明确不同 → 直接返回 False
    3. 规则判断相同或无法判断 → 使用模型语义相似度辅助判断

    Args:
        name_a: 物料 A 名称
        name_b: 物料 B 名称
        desc_a: 物料 A 描述
        desc_b: 物料 B 描述

    Returns:
        (is_same, confidence, reason) 是否同类，置信度，原因
    """
    # 配置
    hybrid_config = SIMILARITY_CONFIG.get('hybrid_judgment', {})
    enabled = hybrid_config.get('enabled', True)
    name_threshold = hybrid_config.get('name_similarity_threshold', 0.65)

    # 1. 规则判断产品类型
    type_a = identify_product_type(name_a)
    type_b = identify_product_type(name_b)

    # 规则判断明确不同 → 直接返回
    if type_a and type_b and type_a != type_b:
        return (False, 0.95, f"规则判断：不同类型 ({type_a} vs {type_b})")

    # 2. 规则判断相同，计算名称语义相似度辅助验证
    name_sim = calculate_name_similarity(name_a, name_b)

    # 规则判断同类 + 名称语义相似度高 → 确认同类
    if type_a and type_b and type_a == type_b:
        if name_sim >= name_threshold:
            return (True, 0.9, f"规则 + 模型：同类 ({type_a})，名称相似度={name_sim:.3f}")
        else:
            # 规则同类但名称语义差异大 → 需要进一步检查（如规格、型号）
            return (True, 0.6, f"规则同类但名称差异大 ({type_a})，名称相似度={name_sim:.3f}")

    # 3. 规则无法判断，完全依赖模型语义相似度
    if not type_a and not type_b:
        if name_sim >= name_threshold:
            return (True, 0.7, f"模型判断：名称相似度={name_sim:.3f}")
        else:
            return (False, 0.8, f"模型判断：名称差异大，相似度={name_sim:.3f}")

    # 4. 一个有类型，一个无类型
    if name_sim >= name_threshold:
        return (True, 0.65, f"混合判断：一个有类型 + 名称相似={name_sim:.3f}")
    else:
        return (False, 0.75, f"混合判断：一个有类型 + 名称差异大={name_sim:.3f}")


def check_key_difference(name_a, name_b, desc_a='', desc_b='', use_model=False):
    """
    检查两个物料是否存在关键差异（如不同的字母代码、不同规格等）
    返回惩罚系数 (0-1)，1 表示无关键差异，0 表示有关键差异

    核心策略：
    1. 提取核心产品词，判断是否是同一种物料
    2. 核心产品词不同 → 直接判定不同物料（惩罚系数 0.1）
    3. 核心产品词同类 → 继续检查规格型号差异

    Args:
        name_a: 物料 A 的名称
        name_b: 物料 B 的名称
        desc_a: 物料 A 的描述（可选）
        desc_b: 物料 B 的描述（可选）
        use_model: 是否在批量分析时使用模型（默认 False，批量分析时禁用模型以提高性能）

    惩罚系数从 config/similarity_rules.yaml 读取
    """
    import re

    # 从配置获取惩罚系数
    penalties = SIMILARITY_CONFIG.get('key_difference_penalties', {})

    # 1. 核心产品词判断（最优先）- 判断是不是同一种物料
    is_same_core, core_a, core_b = is_same_core_product(name_a, name_b, use_model=use_model)

    if not is_same_core:
        # 核心产品词完全不同 → 直接判定不同物料（相似度彻底归零）
        # 不是惩罚，而是直接排除！
        return 0.0

    # 核心产品词相同/同类，继续检查规格型号等差异
    # 合并文本用于后续检查
    text_a = f"{name_a} {desc_a}".strip()
    text_b = f"{name_b} {desc_b}".strip()

    # 1. 检查字母代码差异（如 CNP vs BNP、HPV vs LQ-TBPD）
    # 提取所有字母代码（包含短横线，如 LQ-TBPD）
    codes_a = set(re.findall(r'[A-Z]+(?:-?[A-Z]+)*\d*', text_a.upper()))
    codes_b = set(re.findall(r'[A-Z]+(?:-?[A-Z]+)*\d*', text_b.upper()))

    # 过滤掉太短的代码（单个字母）
    codes_a = {c for c in codes_a if len(c) >= 2}
    codes_b = {c for c in codes_b if len(c) >= 2}

    if codes_a and codes_b:
        # 如果代码完全不同（没有交集），严重惩罚
        if codes_a.isdisjoint(codes_b):
            # 检查是否只是后缀不同（如 SG-5 vs SG-3）
            base_a = {re.sub(r'-?\d+$', '', c) for c in codes_a}
            base_b = {re.sub(r'-?\d+$', '', c) for c in codes_b}
            if base_a != base_b:
                return penalties.get('different_model_code', 0.2)  # 完全不同的型号（如 HPV vs LQ）
            else:
                return penalties.get('same_series_different_model', 0.5)  # 同系列不同型号（如 SG-5 vs SG-3）
        elif codes_a != codes_b:
            return penalties.get('partial_code_difference', 0.6)  # 部分差异

    # 2. 检查尺寸规格差异
    # 增强：识别多种尺寸格式，包括 1400×1200×150
    size_pattern = r'(\d+)\s*[×xX]\s*(\d+)\s*[×xX]?\s*(\d*)\s*(mm|cm|m|英寸)?'
    sizes_a = re.findall(size_pattern, text_a)
    sizes_b = re.findall(size_pattern, text_b)

    # 也识别单一尺寸（如 75mm）
    single_size_pattern = r'(\d+)\s*(mm|cm|m)'
    single_sizes_a = set(re.findall(single_size_pattern, text_a))
    single_sizes_b = set(re.findall(single_size_pattern, text_b))

    # 提取所有数字用于比较
    all_numbers_a = set(re.findall(r'(\d+)(?:\.\d+)?\s*(?:mm|cm|m|×)', text_a))
    all_numbers_b = set(re.findall(r'(\d+)(?:\.\d+)?\s*(?:mm|cm|m|×)', text_b))

    if sizes_a and sizes_b:
        # 都有三组尺寸，比较是否相同
        def normalize_size(size_tuple):
            return tuple(int(s) if s.isdigit() else 0 for s in size_tuple[:3])

        norm_sizes_a = [normalize_size(s) for s in sizes_a]
        norm_sizes_b = [normalize_size(s) for s in sizes_b]

        if set(norm_sizes_a) != set(norm_sizes_b):
            return penalties.get('size_mismatch', 0.4)

    elif single_sizes_a and single_sizes_b:
        # 都有单一尺寸，比较数值
        nums_a = {int(s[0]) for s in single_sizes_a}
        nums_b = {int(s[0]) for s in single_sizes_b}
        if nums_a != nums_b:
            return penalties.get('size_mismatch', 0.25)

    # 混合情况 - 一个有三组尺寸，一个只有单一尺寸
    elif (sizes_a and single_sizes_b) or (single_sizes_a and sizes_b):
        return penalties.get('size_mismatch', 0.2)

    # 都有数字但格式不标准
    elif all_numbers_a and all_numbers_b:
        nums_a = sorted([float(n) for n in all_numbers_a])
        nums_b = sorted([float(n) for n in all_numbers_b])
        if len(nums_a) == len(nums_b):
            for a, b in zip(nums_a, nums_b):
                if a != b:
                    diff_ratio = abs(a - b) / max(a, b, 1)
                    if diff_ratio > 0.1:
                        return penalties.get('size_mismatch', 0.25)

    # 2b. 检查是否有尺寸信息但完全不同（一个有尺寸，一个没有）
    has_size_a = bool(sizes_a or single_sizes_a or re.search(r'\d+[×x]\d+', text_a))
    has_size_b = bool(sizes_b or single_sizes_b or re.search(r'\d+[×x]\d+', text_b))
    if has_size_a and not has_size_b:
        # 一个有规格尺寸，一个没有，可能是完全不同类产品
        return penalties.get('size_mismatch', 0.3)
    elif has_size_b and not has_size_a:
        return penalties.get('size_mismatch', 0.3)

    # 3. 检查温度范围差异（如 200-650℃）
    temp_pattern = r'(\d+)\s*[-~至]\s*(\d+)\s*℃'
    temps_a = re.findall(temp_pattern, text_a)
    temps_b = re.findall(temp_pattern, text_b)

    if temps_a and temps_b:
        # 都有温度范围，比较是否相同
        if temps_a != temps_b:
            return 0.4  # 温度范围不同

    # 3b. 检查特殊参数差异
    # 如 #型号（65#）、纯度% 等
    hash_model_a = re.findall(r'(\d+)\s*#', text_a)
    hash_model_b = re.findall(r'(\d+)\s*#', text_b)
    if hash_model_a and hash_model_b and hash_model_a != hash_model_b:
        return 0.3  # 型号不同

    # 4. 检查浓度/纯度差异
    percent_pattern = r'(\d+)\s*%'
    percents_a = set(re.findall(percent_pattern, text_a))
    percents_b = set(re.findall(percent_pattern, text_b))

    if percents_a and percents_b and percents_a != percents_b:
        return penalties.get('concentration_mismatch', 0.5)

    # 5. 检查颜色差异（如 黄色 vs 白色、红色 vs 蓝色）
    color_keywords = ['黄色', '白色', '黑色', '红色', '蓝色', '绿色', '灰色', '棕色', '紫色', '橙色', '粉色', '青色', '透明']
    colors_found_a = [c for c in color_keywords if c in text_a]
    colors_found_b = [c for c in color_keywords if c in text_b]

    if colors_found_a and colors_found_b and set(colors_found_a) != set(colors_found_b):
        return 0.3  # 颜色不同

    return 1.0  # 无关键差异


# ==================== 传统方法（备选） ====================
# 严格模式配置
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


def calculate_traditional_similarity(desc_a, desc_b, name_a=None, name_b=None, apply_strict=True):
    """传统的 TF-IDF + 编辑距离方法 - 严格模式

    核心逻辑：完全基于物料描述判断相似度
    参数 name_a, name_b 仅保留接口兼容性，实际不使用

    Args:
        desc_a: 描述 A
        desc_b: 描述 B
        name_a: 名称 A（不使用）
        name_b: 名称 B（不使用）
        apply_strict: 是否应用严格模式

    Returns:
        similarity: 相似度分数
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    import Levenshtein

    # 只处理描述，完全忽略名称
    desc_a_proc = preprocess_text(desc_a)
    desc_b_proc = preprocess_text(desc_b)

    # 如果两个描述都为空，返回 0
    if not desc_a_proc and not desc_b_proc:
        return 0.0

    # 计算描述相似度
    if desc_a_proc and desc_b_proc:
        tfidf = TfidfVectorizer()
        try:
            tfidf_matrix = tfidf.fit_transform([desc_a_proc, desc_b_proc])
            cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            base_sim = float(cosine_sim)
        except:
            # 如果 TF-IDF 失败，使用编辑距离作为备选
            base_sim = 1 - Levenshtein.distance(desc_a_proc, desc_b_proc) / max(len(desc_a_proc), len(desc_b_proc), 1)

        # 严格模式：应用额外惩罚
        if apply_strict and STRICT_MODE:
            # 0. 首先检查规格参数冲突（型号数字、电气参数等）
            spec_conflict, _ = has_spec_conflict(desc_a, desc_b, strict_mode=True)
            if spec_conflict:
                return 0.0  # 规格冲突直接返回 0

            # 1. 描述长度差异惩罚
            len_a, len_b = len(desc_a_proc), len(desc_b_proc)
            len_ratio = min(len_a, len_b) / max(len_a, len_b, 1)
            if len_ratio < 0.7:  # 长度差异超过 30%
                length_penalty = LENGTH_PENALTY_FACTOR * (1 - len_ratio)
                base_sim -= length_penalty

            # 2. 关键词缺失检查
            keywords_a = set(desc_a_proc.split())
            keywords_b = set(desc_b_proc.split())
            # 检查短描述是否包含长描述的核心词
            if len(keywords_a) > 3 and len(keywords_b) > 3:
                if not keywords_a.issubset(keywords_b) and not keywords_b.issubset(keywords_a):
                    # 有独特关键词，降低相似度
                    base_sim -= 0.1

            # 3. 如果低于阈值，返回 0（严格过滤）
            if base_sim < BASE_THRESHOLD:
                return 0.0

        return base_sim
    else:
        # 只有一个有描述，不认为相似
        return 0.0


# ==================== 全局引擎实例 ====================
gpu_engine = GPUSimilarityEngine()


# ==================== API 函数 ====================
def calculate_gpu_similarity(desc_a, desc_b, name_a, name_b):
    """计算两个物料的 GPU 相似度

    核心逻辑：完全基于物料描述判断相似度，名称仅供参考
    """
    gpu_engine.load_model()

    # 直接使用原始描述，不做名称混合
    desc_a_proc = preprocess_text(desc_a)
    desc_b_proc = preprocess_text(desc_b)

    # 核心：只使用描述进行语义编码（如果没有描述则返回 0）
    if not desc_a_proc and not desc_b_proc:
        return 0.0
    elif not desc_a_proc:
        text_a = "空描述"
    else:
        text_a = desc_a_proc

    if not desc_b_proc:
        text_b = "空描述"
    else:
        text_b = desc_b_proc

    embeddings = gpu_engine.encode_batch([text_a, text_b])
    similarity = cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]

    return float(similarity)


def calculate_batch_gpu_similarity(data, threshold=0.7):
    """批量计算物料相似度"""
    return gpu_engine.find_similar_pairs(data, threshold=threshold)


def get_gpu_status():
    """获取 GPU 状态"""
    return gpu_engine.get_gpu_info()
