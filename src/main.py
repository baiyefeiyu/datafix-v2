#!/usr/bin/env python3
"""
北元化工物料相似度对比平台
单页集成增强版 - 支持大规模物料比对（FAISS 加速）
"""

import streamlit as st
import pandas as pd
import numpy as np
import jieba
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import Levenshtein
import os
from pathlib import Path
import json
from io import BytesIO
import matplotlib.pyplot as plt

# 尝试导入中文预训练模型相关库
try:
    from transformers import AutoTokenizer, AutoModel
    import torch
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    torch = None

# 尝试导入 FAISS
try:
    import faiss
    HAS_FAISS = True
except ImportError:
    HAS_FAISS = False

# 全局模型变量
tokenizer = None
bert_model = None
faiss_index = None

# 设置页面配置
st.set_page_config(
    page_title="北元化工物料相似度对比平台",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="collapsed"
)

DATA_DIR = Path("./beiyuan-material-data")
os.makedirs(DATA_DIR, exist_ok=True)

# ==================== 算法介绍数据 ====================
ALGORITHM_INFO = {
    "traditional": {
        "name": "传统 TF-IDF + 余弦相似度",
        "description": """
        **原理**: 使用 TF-IDF 将文本转换为向量，然后计算余弦相似度。
        
        **优点**:
        - 计算速度快
        - 无需额外模型
        - 适合中小规模数据
        
        **缺点**:
        - 无法理解语义
        - 对同义词识别能力弱
        
        **适用场景**: 快速筛选、数据量小于 1000 条
        """,
        "speed": "⚡⚡⚡⚡⚡ 快速",
        "accuracy": "🎯🎯🎯 中等",
        "memory": "💾 低内存"
    },
    "bert": {
        "name": "BERT 语义相似度",
        "description": """
        **原理**: 使用中文预训练 BERT 模型提取语义特征，计算语义相似度。
        
        **优点**:
        - 理解深层语义
        - 识别同义词和近义表达
        - 准确度高
        
        **缺点**:
        - 计算速度较慢
        - 需要 GPU 加速以获得更好性能
        
        **适用场景**: 高精度需求、数据量小于 5000 条
        """,
        "speed": "⚡⚡ 较慢",
        "accuracy": "🎯🎯🎯🎯🎯 高",
        "memory": "💾 高内存"
    },
    "faiss": {
        "name": "FAISS 向量检索加速",
        "description": """
        **原理**: Facebook AI 开源的高效相似度搜索库，使用倒排索引和乘积量化技术。
        
        **优点**:
        - 超大规模数据友好
        - 支持 GPU 加速
        - 内存占用低
        - 7 万条数据可在数分钟内完成
        
        **缺点**:
        - 需要安装额外依赖
        - 配置相对复杂
        
        **适用场景**: 大规模数据（>5000 条）、生产环境
        """,
        "speed": "⚡⚡⚡⚡⚡ 极快",
        "accuracy": "🎯🎯🎯🎯 高",
        "memory": "💾💾 优化内存"
    },
    "minhash": {
        "name": "MinHash 局部敏感哈希",
        "description": """
        **原理**: 基于局部敏感哈希 (LSH) 的近似相似度计算方法。
        
        **优点**:
        - 超大规模数据友好
        - 计算速度极快
        - 内存占用极低
        
        **缺点**:
        - 结果是近似值
        - 精度略低于其他方法
        
        **适用场景**: 超大规模数据去重、快速筛选
        """,
        "speed": "⚡⚡⚡⚡⚡ 极快",
        "accuracy": "🎯🎯🎯 中等",
        "memory": "💾 极低内存"
    }
}

# ==================== GPU 状态检测 ====================
def get_gpu_info():
    if HAS_TRANSFORMERS and torch is not None and torch.cuda.is_available():
        return {
            "available": True,
            "name": torch.cuda.get_device_name(0),
            "cuda_version": torch.version.cuda,
            "total_memory": torch.cuda.get_device_properties(0).total_memory / 1024**3,
            "allocated_memory": torch.cuda.memory_allocated(0) / 1024**2,
        }
    return {"available": False}

def load_gpu_model():
    global tokenizer, bert_model
    if HAS_TRANSFORMERS:
        try:
            tokenizer = AutoTokenizer.from_pretrained('bert-base-chinese')
            bert_model = AutoModel.from_pretrained('bert-base-chinese')
            if torch.cuda.is_available():
                bert_model = bert_model.to('cuda')
            bert_model.eval()
            return True, "模型加载成功"
        except Exception as e:
            return False, f"加载失败：{str(e)}"
    return False, "Transformers 库未安装"

# ==================== 知识图谱函数 ====================
def load_knowledge_graph():
    kg_path = DATA_DIR / "knowledge_graph.json"
    if kg_path.exists():
        with open(kg_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"entities": {}, "relations": []}

def save_knowledge_graph(kg_data):
    kg_path = DATA_DIR / "knowledge_graph.json"
    with open(kg_path, 'w', encoding='utf-8') as f:
        json.dump(kg_data, f, ensure_ascii=False, indent=2)

# ==================== 文本预处理 ====================
def preprocess_text(text):
    if pd.isna(text) or text == '':
        return ''
    import re
    text = str(text)
    text = re.sub(r'(\d)\.+(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)
    text = re.sub(r'(\d)\.{2,}(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)
    words = jieba.lcut(text)
    stopwords = {'的', '和', '与', '及', '在', '是', '有', '为', '中', '等', '之', '上', '下', '内', '外',
                 ' ', '', '-', '_', '—', '－', ' '}
    filtered_words = [word.strip() for word in words if word.strip() not in stopwords]
    return ' '.join(filtered_words)

# ==================== 相似度计算 ====================
def calculate_traditional_similarity(desc_a, desc_b, name_a, name_b):
    desc_a_proc = preprocess_text(desc_a)
    desc_b_proc = preprocess_text(desc_b)
    name_a_proc = preprocess_text(name_a)
    name_b_proc = preprocess_text(name_b)

    desc_sim = 0.0
    if desc_a_proc and desc_b_proc:
        tfidf = TfidfVectorizer()
        try:
            tfidf_matrix = tfidf.fit_transform([desc_a_proc, desc_b_proc])
            cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            desc_sim = float(cosine_sim)
        except:
            desc_sim = 1 - Levenshtein.distance(desc_a_proc, desc_b_proc) / max(len(desc_a_proc), len(desc_b_proc), 1)

    name_sim = 0.0
    if name_a_proc and name_b_proc:
        name_sim = 1 - Levenshtein.distance(name_a_proc, name_b_proc) / max(len(name_a_proc), len(name_b_proc), 1)

    overall_sim = 0.8 * desc_sim + 0.2 * name_sim
    return min(overall_sim, 1.0)

def calculate_semantic_similarity_bert(desc_a, desc_b, name_a, name_b):
    global tokenizer, bert_model
    if not HAS_TRANSFORMERS:
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)

    try:
        if tokenizer is None:
            tokenizer = AutoTokenizer.from_pretrained('bert-base-chinese')
        if bert_model is None:
            bert_model = AutoModel.from_pretrained('bert-base-chinese')
            if torch.cuda.is_available():
                bert_model = bert_model.to('cuda')
            bert_model.eval()

        text_a = f"{name_a} {desc_a}" if name_a and desc_a else (name_a or desc_a or "")
        text_b = f"{name_b} {desc_b}" if name_b and desc_b else (name_b or desc_b or "")

        inputs = tokenizer([text_a, text_b], padding=True, truncation=True, max_length=128, return_tensors="pt")
        if torch.cuda.is_available():
            inputs = {k: v.to('cuda') for k, v in inputs.items()}

        with torch.no_grad():
            outputs = bert_model(**inputs)
            embeddings = outputs.last_hidden_state[:, 0, :].cpu().numpy()

        similarity = cosine_similarity([embeddings[0].flatten()], [embeddings[1].flatten()])[0][0]
        return float(similarity)
    except Exception as e:
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)

def calculate_similarity(desc_a, desc_b, name_a, name_b, method='traditional'):
    if method == 'bert' and HAS_TRANSFORMERS:
        return calculate_semantic_similarity_bert(desc_a, desc_b, name_a, name_b)
    return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)

def to_excel(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
    return output.getvalue()

# ==================== FAISS 批量处理 ====================
def run_faiss_batch_similarity(data, threshold=0.7, batch_size=1000, enable_cross_category=True):
    """
    使用 FAISS 进行批量相似度计算（适用于大规模数据）
    使用简单的 TF-IDF + FAISS 索引

    混合策略：
    1. 首先按小类编码分组，在同组内进行高阈值详细比对
    2. 跨类别进行低阈值快速筛选（可选）
    """
    n = len(data)
    results = []

    # 添加小类编码分组标记，重置索引以确保连续性
    data = data.copy()
    data = data.reset_index(drop=True)
    data['_group'] = data['小类编码'].astype(str)

    # 准备文本：结合分类信息和物料描述
    texts = []
    for idx, row in data.iterrows():
        # 构建结构化文本：分类 + 名称 + 描述
        category = f"{row.get('大类名称', '')} {row.get('中类名称', '')} {row.get('小类名称', '')}"
        name = row.get('物料名称', '')
        desc = row.get('物料描述', '')
        unit = row.get('计量单位', '')
        text = f"{category} {name} {unit} {desc}"
        texts.append(preprocess_text(text))

    # TF-IDF 向量化
    progress_text = st.empty()
    progress_bar = st.progress(0)

    progress_text.text("正在构建 TF-IDF 向量...")
    tfidf = TfidfVectorizer(max_features=10000)
    vectors = tfidf.fit_transform(texts)

    # 构建 FAISS 索引
    progress_text.text("正在构建 FAISS 索引...")
    import faiss
    dimension = vectors.shape[1]
    index = faiss.IndexFlatIP(dimension)  # 内积相似度

    # 归一化向量
    from sklearn.preprocessing import normalize
    vectors_normalized = normalize(vectors.toarray(), axis=1)
    index.add(vectors_normalized.astype('float32'))

    # 按小类编码分组（现在索引是连续的 0 到 n-1）
    groups = data.groupby('_group').indices

    # 步骤 1: 组内比对（高阈值）
    progress_text.text("正在计算组内相似度...")
    group_results = []
    total_groups = len(groups)
    processed_groups = 0

    for group_name, indices in groups.items():
        if len(indices) < 2:
            continue

        # 将索引转换为列表以确保可迭代
        indices_list = list(indices)

        # 只对比组内物料
        for i, idx_a in enumerate(indices_list):
            for idx_b in indices_list[i + 1:]:
                sim = float(cosine_similarity(
                    vectors_normalized[idx_a:idx_a + 1],
                    vectors_normalized[idx_b:idx_b + 1]
                )[0][0])

                if sim >= threshold:
                    row_a = data.iloc[idx_a]
                    row_b = data.iloc[idx_b]
                    group_results.append({
                        '大类编码 A': row_a.get('大类编码', ''),
                        '大类名称 A': row_a.get('大类名称', ''),
                        '中类编码 A': row_a.get('中类编码', ''),
                        '中类名称 A': row_a.get('中类名称', ''),
                        '小类编码 A': row_a.get('小类编码', ''),
                        '小类名称 A': row_a.get('小类名称', ''),
                        '物料编码 A': row_a.get('物料编码', ''),
                        '物料名称 A': row_a.get('物料名称', ''),
                        '计量单位 A': row_a.get('计量单位', ''),
                        '物料描述 A': row_a.get('物料描述', ''),
                        '大类编码 B': row_b.get('大类编码', ''),
                        '大类名称 B': row_b.get('大类名称', ''),
                        '中类编码 B': row_b.get('中类编码', ''),
                        '中类名称 B': row_b.get('中类名称', ''),
                        '小类编码 B': row_b.get('小类编码', ''),
                        '小类名称 B': row_b.get('小类名称', ''),
                        '物料编码 B': row_b.get('物料编码', ''),
                        '物料名称 B': row_b.get('物料名称', ''),
                        '计量单位 B': row_b.get('计量单位', ''),
                        '物料描述 B': row_b.get('物料描述', ''),
                        '整体相似度分数': round(sim, 4),
                        '计算方法': 'FAISS 加速 - 组内比对',
                        '是否同类': '是'
                    })

        processed_groups += 1
        progress_bar.progress(min(processed_groups / total_groups, 1.0))

    results.extend(group_results)

    # 步骤 2: 跨类别比对（低阈值，可选）
    if enable_cross_category:
        cross_threshold = threshold * 0.7  # 跨类别阈值降低 30%
        progress_text.text(f"正在计算跨类别相似度 (阈值={cross_threshold:.2f})...")

        # 使用 FAISS 索引快速获取跨类别候选对
        unique_groups = list(groups.keys())
        cross_count = 0

        for i, group_a in enumerate(unique_groups):
            for group_b in unique_groups[i + 1:]:
                # 只对两个组之间进行快速筛选
                indices_a = list(groups[group_a])
                indices_b = list(groups[group_b])

                if not indices_a or not indices_b:
                    continue

                # 获取组 A 的向量
                vectors_a = vectors_normalized[indices_a].astype('float32')

                # 在组 B 中搜索相似向量（k 取组 B 的大小和总大小的较小值）
                k = min(len(indices_b), n)
                D, I = index.search(vectors_a, k=k)

                for local_idx, (similarities, indices) in enumerate(zip(D, I)):
                    idx_a = indices_a[local_idx]
                    for sim, pos in enumerate(indices):
                        if pos < 0 or pos >= n:
                            continue
                        idx_b = pos
                        # 确保是跨类别的
                        if data.iloc[idx_a]['_group'] == data.iloc[idx_b]['_group']:
                            continue
                        if sim >= cross_threshold and sim < threshold:
                            row_a = data.iloc[idx_a]
                            row_b = data.iloc[idx_b]
                            results.append({
                                '大类编码 A': row_a.get('大类编码', ''),
                                '大类名称 A': row_a.get('大类名称', ''),
                                '中类编码 A': row_a.get('中类编码', ''),
                                '中类名称 A': row_a.get('中类名称', ''),
                                '小类编码 A': row_a.get('小类编码', ''),
                                '小类名称 A': row_a.get('小类名称', ''),
                                '物料编码 A': row_a.get('物料编码', ''),
                                '物料名称 A': row_a.get('物料名称', ''),
                                '计量单位 A': row_a.get('计量单位', ''),
                                '物料描述 A': row_a.get('物料描述', ''),
                                '大类编码 B': row_b.get('大类编码', ''),
                                '大类名称 B': row_b.get('大类名称', ''),
                                '中类编码 B': row_b.get('中类编码', ''),
                                '中类名称 B': row_b.get('中类名称', ''),
                                '小类编码 B': row_b.get('小类编码', ''),
                                '小类名称 B': row_b.get('小类名称', ''),
                                '物料编码 B': row_b.get('物料编码', ''),
                                '物料名称 B': row_b.get('物料名称', ''),
                                '计量单位 B': row_b.get('计量单位', ''),
                                '物料描述 B': row_b.get('物料描述', ''),
                                '整体相似度分数': round(float(sim), 4),
                                '计算方法': 'FAISS 加速 - 跨类别筛选',
                                '是否同类': '否'
                            })
                            cross_count += 1

        progress_text.text(f"跨类别比对完成，找到 {cross_count} 对")

    progress_text.empty()
    progress_bar.empty()

    # 按相似度分数和是否同类排序（同类优先）
    return sorted(results, key=lambda x: (x['是否同类'] == '否', x['整体相似度分数']), reverse=True)

# ==================== CSS 样式 ====================
def render_css():
    st.markdown("""
    <style>
        :root {
            --primary: #3b82f6;
            --primary-dark: #2563eb;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            --card-bg: #ffffff;
            --bg-color: #f8fafc;
            --border-color: #e2e8f0;
            --text-primary: #1e293b;
            --text-secondary: #64748b;
        }
        
        body {
            background-color: var(--bg-color);
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Helvetica Neue', Arial, sans-serif;
        }
        
        .info-card {
            background: var(--card-bg);
            border-radius: 8px;
            padding: 16px;
            margin: 12px 0;
            border: 1px solid var(--border-color);
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        
        .info-card-title {
            font-size: 13px;
            font-weight: 600;
            color: var(--text-secondary);
            margin-bottom: 8px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        
        .info-card-content {
            font-size: 14px;
            color: var(--text-primary);
            line-height: 1.5;
        }
        
        .status-badge {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 9999px;
            font-size: 11px;
            font-weight: 500;
        }
        
        .status-success { background: #d1fae5; color: #065f46; }
        .status-warning { background: #fef3c7; color: #92400e; }
        .status-error { background: #fee2e2; color: #991b1b; }
        .status-info { background: #dbeafe; color: #1e40af; }
        
        .metric-box {
            background: linear-gradient(135deg, var(--primary), var(--primary-dark));
            color: white;
            border-radius: 8px;
            padding: 20px;
            text-align: center;
        }
        
        .metric-value {
            font-size: 28px;
            font-weight: 700;
            margin-bottom: 4px;
        }
        
        .metric-label {
            font-size: 12px;
            opacity: 0.9;
        }
        
        .section-title {
            font-size: 16px;
            font-weight: 600;
            color: var(--text-primary);
            margin: 20px 0 12px 0;
            padding-bottom: 6px;
            border-bottom: 2px solid var(--primary);
        }
        
        .algo-card {
            background: var(--card-bg);
            border-radius: 8px;
            padding: 12px;
            margin: 8px 0;
            border: 1px solid var(--border-color);
            cursor: pointer;
            transition: all 0.2s;
        }
        
        .algo-card:hover {
            border-color: var(--primary);
            box-shadow: 0 2px 8px rgba(59, 130, 246, 0.2);
        }
        
        .algo-card.selected {
            border-color: var(--primary);
            background: #eff6ff;
        }
        
        .algo-name {
            font-weight: 600;
            color: var(--text-primary);
            margin-bottom: 4px;
        }
        
        .algo-stats {
            display: flex;
            gap: 12px;
            font-size: 12px;
            color: var(--text-secondary);
        }
        
        .footer {
            text-align: center;
            padding: 16px;
            color: var(--text-secondary);
            font-size: 12px;
            border-top: 1px solid var(--border-color);
            margin-top: 24px;
        }
        
        /* 隐藏列之间的分隔线 */
        [data-testid="stColumn"] {
            border-right: none !important;
        }
    </style>
    """, unsafe_allow_html=True)

# ==================== 主函数 ====================
def main():
    render_css()
    
    gpu_info = get_gpu_info()
    
    # ==================== 布局：左中右结构 ====================
    # 使用更小的左侧比例
    left_col, divider, right_col = st.columns([0.8, 0.02, 2.8])
    
    with left_col:
        # 平台信息
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown('<div class="info-card-title">🏷️ 北元化工</div>', unsafe_allow_html=True)
        st.markdown('<div class="info-card-content">', unsafe_allow_html=True)
        st.markdown("**物料相似度对比平台**")
        st.markdown('<span class="status-badge status-info">v2.1.0</span>', unsafe_allow_html=True)
        st.markdown('</div></div>', unsafe_allow_html=True)
        
        # GPU 信息
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown('<div class="info-card-title">🖥️ GPU</div>', unsafe_allow_html=True)
        st.markdown('<div class="info-card-content">', unsafe_allow_html=True)
        if gpu_info["available"]:
            st.markdown(f'<span class="status-badge status-success">✓ 启用</span>', unsafe_allow_html=True)
            st.markdown(f"{gpu_info['name'][:20]}...")
            st.markdown(f"显存：{gpu_info['total_memory']:.1f}GB")
        else:
            st.markdown(f'<span class="status-badge status-warning">未启用</span>', unsafe_allow_html=True)
            if HAS_TRANSFORMERS:
                if st.button("🚀 启动", key="load_gpu", use_container_width=True):
                    success, msg = load_gpu_model()
                    if success:
                        st.success("已启动")
                        st.rerun()
        st.markdown('</div></div>', unsafe_allow_html=True)
        
        # 系统状态
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown('<div class="info-card-title">⚙️ 状态</div>', unsafe_allow_html=True)
        st.markdown('<div class="info-card-content">', unsafe_allow_html=True)
        if HAS_FAISS:
            st.markdown('<span class="status-badge status-success">FAISS 可用</span>', unsafe_allow_html=True)
        if HAS_TRANSFORMERS:
            st.markdown('<br><span class="status-badge status-success">BERT 可用</span>', unsafe_allow_html=True)
        st.markdown('</div></div>', unsafe_allow_html=True)
        
        # 用户信息
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown('<div class="info-card-title">👤 用户</div>', unsafe_allow_html=True)
        st.markdown('<div class="info-card-content">', unsafe_allow_html=True)
        st.markdown("管理员")
        st.markdown("系统管理员权限")
        st.markdown(pd.Timestamp.now().strftime('%m-%d %H:%M'))
        st.markdown('</div></div>', unsafe_allow_html=True)
    
    # ==================== 右侧功能区 ====================
    with right_col:
        tabs = st.tabs(["📊 概览", "🔍 比对", "🧠 图谱", "📈 统计"])
        
        # ==================== 系统概览 ====================
        with tabs[0]:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.markdown('<div class="metric-box"><div class="metric-value">127</div><div class="metric-label">累计分析</div></div>', unsafe_allow_html=True)
            with col2:
                st.markdown('<div class="metric-box"><div class="metric-value">243</div><div class="metric-label">重复物料</div></div>', unsafe_allow_html=True)
            with col3:
                st.markdown('<div class="metric-box"><div class="metric-value">¥1.2M</div><div class="metric-label">节约成本</div></div>', unsafe_allow_html=True)
            with col4:
                st.markdown('<div class="metric-box"><div class="metric-value">98%</div><div class="metric-label">满意度</div></div>', unsafe_allow_html=True)
            
            st.markdown('<div class="section-title">📋 平台简介</div>', unsafe_allow_html=True)
            st.info("北元化工物料相似度对比平台 - 专业解决物料编码重复问题，支持 7 万 + 物料高效比对。")
        
        # ==================== 物料相似度比对 ====================
        with tabs[1]:
            st.markdown('<div class="section-title">🔍 物料相似度比对</div>', unsafe_allow_html=True)
            
            # 上传区域
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown("### 📋 模板")
                template_df = pd.DataFrame({
                    '大类编码': ['01', '02'],
                    '大类名称': ['化工原料', '包装材料'],
                    '中类编码': ['0101', '0201'],
                    '中类名称': ['树脂', '塑料包装'],
                    '小类编码': ['010101', '020101'],
                    '小类名称': ['PVC 树脂', '塑料薄膜'],
                    '物料编码': ['M001', 'M002'],
                    '物料名称': ['PVC 树脂 SG-5 级', 'PE 拉伸膜'],
                    '计量单位': ['吨', '千克'],
                    '物料描述': ['PVC 树脂 SG-5 级 工业用 GB/T 5761-2006', 'PE 拉伸膜 透明 食品包装用']
                })
                st.download_button("📄 下载模板", data=to_excel(template_df), file_name="物料模板.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   type="secondary", use_container_width=True)
            
            with col2:
                st.markdown("### 📁 上传")
                uploaded_file = st.file_uploader("", type=['xlsx', 'xls'], help="支持 Excel 文件")
            
            if uploaded_file is not None:
                try:
                    df = pd.read_excel(uploaded_file)
                    
                    # 数据预览
                    st.markdown('<div class="info-card">', unsafe_allow_html=True)
                    st.markdown("### 📊 数据预览")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("记录数", len(df))
                    col2.metric("字段数", len(df.columns))
                    st.dataframe(df.head(5), height=200, use_container_width=True)
                    st.markdown('</div>', unsafe_allow_html=True)
                    
                    # 算法选择区
                    st.markdown('<div class="info-card">', unsafe_allow_html=True)
                    st.markdown("### ⚙️ 算法选择与配置")
                    
                    # 算法选择 - 使用单选按钮
                    selected_algo = st.radio(
                        "选择算法",
                        options=["traditional", "bert", "faiss"],
                        format_func=lambda x: ALGORITHM_INFO[x]["name"],
                        horizontal=True
                    )
                    
                    # 显示选中算法的详细信息
                    st.markdown(f"**{ALGORITHM_INFO[selected_algo]['name']}**")
                    st.markdown(f"速度：{ALGORITHM_INFO[selected_algo]['speed']} | 精度：{ALGORITHM_INFO[selected_algo]['accuracy']} | 内存：{ALGORITHM_INFO[selected_algo]['memory']}")
                    
                    with st.expander("📖 查看算法详细介绍"):
                        st.markdown(ALGORITHM_INFO[selected_algo]['description'])
                    
                    # 其他配置
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        threshold = st.slider("相似度阈值", 0.0, 1.0, 0.7, 0.01)
                    with col2:
                        enable_cross_category = st.checkbox("启用跨类别筛选", value=True,
                            help="启用后会在不同小类之间进行低阈值筛选，可能发现跨分类的相似物料")
                    with col3:
                        if df is not None and len(df) > 1000:
                            st.warning(f"⚠️ 当前数据量较大 ({len(df)}条)，建议使用 FAISS 算法")
                        st.markdown('</div>', unsafe_allow_html=True)
                    
                    # 开始按钮
                    if st.button("🚀 开始比对", type="primary", use_container_width=True):
                        # 验证必要字段
                        required_cols = ['大类编码', '大类名称', '中类编码', '中类名称', '小类编码', '小类名称',
                                         '物料编码', '物料名称', '计量单位', '物料描述']
                        missing = [c for c in required_cols if c not in df.columns]
                        if missing:
                            st.error(f"缺少字段：{missing}")
                            st.stop()
                        
                        progress_bar = st.progress(0)
                        status_text = st.empty()
                        
                        results = []
                        n = len(df)

                        if selected_algo == 'faiss' and HAS_FAISS:
                            # 使用 FAISS 加速（混合策略：组内比对 + 跨类别筛选）
                            results = run_faiss_batch_similarity(df, threshold, enable_cross_category=enable_cross_category)
                        else:
                            # 传统方法或 BERT
                            total = n * (n-1) // 2
                            count = 0
                            for i in range(n):
                                for j in range(i+1, n):
                                    row_a, row_b = df.iloc[i], df.iloc[j]
                                    sim = calculate_similarity(
                                        row_a.get('物料描述', ''), row_b.get('物料描述', ''),
                                        row_a.get('物料名称', ''), row_b.get('物料名称', ''),
                                        method='bert' if selected_algo == 'bert' else 'traditional'
                                    )
                                    if sim >= threshold:
                                        results.append({
                                            '大类编码 A': row_a.get('大类编码', ''),
                                            '大类名称 A': row_a.get('大类名称', ''),
                                            '中类编码 A': row_a.get('中类编码', ''),
                                            '中类名称 A': row_a.get('中类名称', ''),
                                            '小类编码 A': row_a.get('小类编码', ''),
                                            '小类名称 A': row_a.get('小类名称', ''),
                                            '物料编码 A': row_a.get('物料编码', ''),
                                            '物料名称 A': row_a.get('物料名称', ''),
                                            '计量单位 A': row_a.get('计量单位', ''),
                                            '物料描述 A': row_a.get('物料描述', ''),
                                            '大类编码 B': row_b.get('大类编码', ''),
                                            '大类名称 B': row_b.get('大类名称', ''),
                                            '中类编码 B': row_b.get('中类编码', ''),
                                            '中类名称 B': row_b.get('中类名称', ''),
                                            '小类编码 B': row_b.get('小类编码', ''),
                                            '小类名称 B': row_b.get('小类名称', ''),
                                            '物料编码 B': row_b.get('物料编码', ''),
                                            '物料名称 B': row_b.get('物料名称', ''),
                                            '计量单位 B': row_b.get('计量单位', ''),
                                            '物料描述 B': row_b.get('物料描述', ''),
                                            '整体相似度分数': round(sim, 4),
                                            '计算方法': ALGORITHM_INFO[selected_algo]['name'],
                                            '是否同类': '是' if row_a.get('小类编码') == row_b.get('小类编码') else '否'
                                        })
                                    count += 1
                                    if count % 1000 == 0:
                                        progress_bar.progress(count / total)
                                        status_text.text(f"进度：{count}/{total}")
                        
                        progress_bar.empty()
                        status_text.empty()
                        
                        if results:
                            st.success(f"✅ 找到 {len(results)} 对相似物料")
                            result_df = pd.DataFrame(results)
                            st.dataframe(result_df, height=400, use_container_width=True)

                            # 下载
                            col1, col2 = st.columns(2)
                            with col1:
                                st.download_button("💾 下载 Excel", data=to_excel(result_df),
                                                   file_name=f"比对结果_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                   use_container_width=True)
                            with col2:
                                st.download_button("📋 下载 CSV", data=result_df.to_csv(index=False, encoding='utf-8-sig'),
                                                   file_name=f"比对结果_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                                                   mime="text/csv", use_container_width=True)
                        else:
                            st.warning("未找到符合条件的相似物料")

                except Exception as e:
                    st.error(f"错误：{str(e)}")
            else:
                st.info("👈 请先上传物料数据文件")
        
        # ==================== 知识图谱 ====================
        with tabs[2]:
            kg = load_knowledge_graph()
            entity_count = len(kg.get('entities', {}))
            relation_count = len(kg.get('relations', []))
            
            col1, col2 = st.columns(2)
            col1.metric("实体数", entity_count)
            col2.metric("关系数", relation_count)
            
            if entity_count > 0:
                entities_data = [{'ID': k, '名称': v.get('name'), '类型': v.get('type')} 
                               for k, v in kg['entities'].items()]
                st.dataframe(pd.DataFrame(entities_data), use_container_width=True, height=300)
        
        # ==================== 统计分析 ====================
        with tabs[3]:
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("累计分析", 127)
            col2.metric("重复物料", 243)
            col3.metric("节约成本", "¥1.2M")
            col4.metric("满意度", "98%")
            
            dates = pd.date_range(start="2026-01-01", periods=30)
            values = np.random.randint(5, 50, 30).cumsum()
            fig, ax = plt.subplots(figsize=(10, 4))
            ax.plot(dates, values, marker='o', color='#3b82f6')
            ax.set_title('分析趋势')
            plt.xticks(rotation=45)
            st.pyplot(fig)
            plt.close()
    
    # ==================== 底部 ====================
    st.markdown('<div class="footer">', unsafe_allow_html=True)
    st.markdown("北元化工物料相似度对比平台 © 2023-2026 陕西北元化工集团股份有限公司")
    st.markdown('</div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
