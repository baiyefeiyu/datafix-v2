import streamlit as st
import pandas as pd
import numpy as np
import jieba
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import Levenshtein
import os
from pathlib import Path
import pickle
import json
from io import BytesIO
import matplotlib.pyplot as plt

# 设置页面配置 - 采用宽屏模式以便更好地展示内容
st.set_page_config(
    page_title="北元化工物料相似度对比平台",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 创建数据目录
DATA_DIR = Path("./beiyuan-material-data")
os.makedirs(DATA_DIR, exist_ok=True)

# 尝试预加载中文预训练模型（在应用启动时）
MODEL_LOADED_SUCCESSFULLY = False
TRANSFORMERS_AVAILABLE = False
GLOBAL_TOKENIZER = None
GLOBAL_BERT_MODEL = None

try:
    from transformers import AutoTokenizer, AutoModel
    import torch
    TRANSFORMERS_AVAILABLE = True

    # 尝试加载中文BERT模型
    try:
        GLOBAL_TOKENIZER = AutoTokenizer.from_pretrained('bert-base-chinese', cache_dir='./cache', local_files_only=True)
        GLOBAL_BERT_MODEL = AutoModel.from_pretrained('bert-base-chinese', cache_dir='./cache', local_files_only=True)
        MODEL_LOADED_SUCCESSFULLY = True
        print("✅ 中文预训练模型加载成功")
    except:
        # 如果本地模型不可用，仍可使用传统方法
        print("⚠️ 未找到本地中文预训练模型，将使用传统方法")
        MODEL_LOADED_SUCCESSFULLY = False
except ImportError:
    print("⚠️ transformers库未安装，将使用传统方法")
    TRANSFORMERS_AVAILABLE = False

def load_knowledge_graph():
    """加载知识图谱（如果存在）"""
    kg_path = DATA_DIR / "knowledge_graph.json"
    if kg_path.exists():
        with open(kg_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    # 返回默认的空知识图谱结构
    return {"entities": {}, "relations": []}


def save_knowledge_graph(kg_data):
    """保存知识图谱"""
    kg_path = DATA_DIR / "knowledge_graph.json"
    with open(kg_path, 'w', encoding='utf-8') as f:
        json.dump(kg_data, f, ensure_ascii=False, indent=2)


def get_kg_template_data():
    """获取知识图谱Excel模板数据"""
    # 定义知识图谱的模板数据结构
    template_data = {
        '实体ID': ['ENT001', 'ENT002'],
        '实体名称': ['PVC树脂SG-5级', '工业级PVC树脂SG5型'],
        '实体类型': ['物料', '物料'],
        '属性': ['{"规格":"SG-5", "用途":"工业"}', '{"规格":"SG5型", "用途":"工业", "标准":"国标"}'],
        '关联实体ID': ['ENT002', 'ENT001'],
        '关系类型': ['同类物料', '同类物料'],
        '关系强度': [0.8, 0.8]
    }
    return template_data


def import_kg_from_excel(file):
    """从Excel文件导入知识图谱"""
    try:
        df = pd.read_excel(file)
        kg_data = {"entities": {}, "relations": []}

        # 遍历每一行数据，构建知识图谱
        for _, row in df.iterrows():
            entity_id = str(row.get('实体ID', ''))
            entity_name = str(row.get('实体名称', ''))
            entity_type = str(row.get('实体类型', ''))

            # 解析属性字符串
            attributes_str = str(row.get('属性', '{}'))
            try:
                attributes = json.loads(attributes_str) if attributes_str != '{}' else {}
            except:
                attributes = {}

            # 添加实体到知识图谱
            kg_data["entities"][entity_id] = {
                "name": entity_name,
                "type": entity_type,
                "attributes": attributes
            }

            # 添加关系
            related_entity_id = str(row.get('关联实体ID', ''))
            relation_type = str(row.get('关系类型', ''))
            relation_strength = float(row.get('关系强度', 0.5)) if pd.notna(row.get('关系强度')) else 0.5

            if related_entity_id and relation_type:
                kg_data["relations"].append({
                    "from": entity_id,
                    "to": related_entity_id,
                    "type": relation_type,
                    "strength": relation_strength
                })

        return kg_data
    except Exception as e:
        st.error(f"导入知识图谱时发生错误: {str(e)}")
        return None


def preprocess_text(text):
    """文本预处理函数"""
    if pd.isna(text) or text == '':
        return ''

    import re
    text = str(text)

    # 处理数字与单位之间的多余点号，但保留小数点
    # 如："72.mm" -> "72mm", "7.2mm" -> "7.2mm" (不变)
    # 只处理数字+点号+单位的模式，且点号前后都是非数字字符
    text = re.sub(r'(\d)\.+(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)

    # 处理连续的多个点号（非小数点）, 如 "72...mm" -> "72mm"
    text = re.sub(r'(\d)\.{2,}(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)

    # 使用jieba进行中文分词
    words = jieba.lcut(text)

    # 去除常见的标点符号和无意义词
    stopwords = {'的', '和', '与', '及', '在', '是', '有', '为', '中', '等', '之', '上', '下', '内', '外',
                 ' ', '', '-', '_', '—', '－', '　'}
    filtered_words = [word.strip() for word in words if word.strip() not in stopwords]

    return ' '.join(filtered_words)


def calculate_traditional_similarity(desc_a, desc_b, name_a, name_b):
    """传统的相似度计算方法"""
    # 文本预处理
    desc_a_proc = preprocess_text(desc_a)
    desc_b_proc = preprocess_text(desc_b)
    name_a_proc = preprocess_text(name_a)
    name_b_proc = preprocess_text(name_b)

    # 长描述相似度（权重80%）
    desc_sim = 0.0
    if desc_a_proc and desc_b_proc:
        # TF-IDF + 余弦相似度
        tfidf = TfidfVectorizer()
        try:
            tfidf_matrix = tfidf.fit_transform([desc_a_proc, desc_b_proc])
            cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            desc_sim = float(cosine_sim)
        except:
            # 如果TF-IDF失败，使用编辑距离作为备选
            desc_sim = 1 - Levenshtein.distance(desc_a_proc, desc_b_proc) / max(len(desc_a_proc), len(desc_b_proc), 1)

    # 物料名称相似度（权重20%）
    name_sim = 0.0
    if name_a_proc and name_b_proc:
        name_sim = 1 - Levenshtein.distance(name_a_proc, name_b_proc) / max(len(name_a_proc), len(name_b_proc), 1)

    # 综合相似度（加权平均）
    overall_sim = 0.8 * desc_sim + 0.2 * name_sim

    return min(overall_sim, 1.0)


def calculate_semantic_similarity_bert(desc_a, desc_b, name_a, name_b):
    """使用中文预训练模型计算相似度"""
    if not MODEL_LOADED_SUCCESSFULLY or GLOBAL_TOKENIZER is None or GLOBAL_BERT_MODEL is None:
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)

    try:
        # 组合描述和名称
        text_a = f"{name_a} {desc_a}" if name_a and desc_a else (name_a or desc_a or "")
        text_b = f"{name_b} {desc_b}" if name_b and desc_b else (name_b or desc_b or "")

        # 编码文本
        inputs = GLOBAL_TOKENIZER([text_a, text_b],
                                 padding=True, truncation=True, max_length=128,
                                 return_tensors="pt")

        with torch.no_grad():
            outputs = GLOBAL_BERT_MODEL(**inputs)
            # 使用[CLS]标记的嵌入作为句子表示
            embeddings = outputs.last_hidden_state[:, 0, :].numpy()

        # 计算余弦相似度
        similarity = cosine_similarity([embeddings[0].flatten()], [embeddings[1].flatten()])[0][0]
        return float(similarity)
    except Exception as e:
        # 静默回退到传统方法
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)


def calculate_knowledge_graph_enhanced_similarity(desc_a, desc_b, name_a, name_b):
    """使用知识图谱增强的相似度计算"""
    # 首先使用语义模型计算基础相似度
    base_sim = calculate_semantic_similarity_bert(desc_a, desc_b, name_a, name_b)

    # 加载知识图谱
    kg = load_knowledge_graph()

    if kg and 'entities' in kg and 'relations' in kg:
        kg_boost = 0.0

        # 在实体中搜索匹配的名称
        entity_a_id = None
        entity_b_id = None

        for ent_id, ent_data in kg['entities'].items():
            if name_a in ent_data.get('name', ''):
                entity_a_id = ent_id
            if name_b in ent_data.get('name', ''):
                entity_b_id = ent_id

        # 如果找到了实体关系，增强相似度
        if entity_a_id and entity_b_id:
            for relation in kg['relations']:
                # 检查两个方向的关系
                if (relation['from'] == entity_a_id and relation['to'] == entity_b_id) or \
                   (relation['from'] == entity_b_id and relation['to'] == entity_a_id):
                    relation_strength = relation.get('strength', 0.5)
                    kg_boost = relation_strength * 0.2  # 最多增加0.2的相似度
                    break  # 找到关系后退出循环

        # 调整相似度
        enhanced_sim = min(base_sim + kg_boost, 1.0)
        return enhanced_sim

    return base_sim


def calculate_similarity(desc_a, desc_b, name_a, name_b, use_advanced=False):
    """计算两个物料的整体相似度"""
    if use_advanced and MODEL_LOADED_SUCCESSFULLY:
        return calculate_knowledge_graph_enhanced_similarity(desc_a, desc_b, name_a, name_b)
    elif use_advanced and not MODEL_LOADED_SUCCESSFULLY:
        # 如果高级功能不可用，则退回到传统方法，不在函数内部显示警告
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)
    else:
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)


def find_duplicates(data, threshold=0.7, use_advanced=False):
    """查找重复物料"""
    results = []
    n = len(data)

    for i in range(n):
        for j in range(i + 1, n):
            row_a = data.iloc[i]
            row_b = data.iloc[j]

            # 计算相似度
            sim_score = calculate_similarity(
                row_a.get('物料长描述', ''), row_b.get('物料长描述', ''),
                row_a.get('物料名称', ''), row_b.get('物料名称', ''),
                use_advanced=use_advanced
            )

            # 只保留相似度超过阈值的结果
            if sim_score >= threshold:
                results.append({
                    '物料编码A': row_a.get('物料编码', ''),
                    '物料名称A': row_a.get('物料名称', ''),
                    '物料长描述A': row_a.get('物料长描述', ''),
                    '物料编码B': row_b.get('物料编码', ''),
                    '物料名称B': row_b.get('物料名称', ''),
                    '物料长描述B': row_b.get('物料长描述', ''),
                    '整体相似度分数': round(sim_score, 4),
                    '计算方法': '高级' if use_advanced and MODEL_LOADED_SUCCESSFULLY else '传统'
                })

    # 按相似度降序排列
    results.sort(key=lambda x: x['整体相似度分数'], reverse=True)
    return results


def to_excel(df):
    """辅助函数：将DataFrame转换为Excel格式"""
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
    processed_data = output.getvalue()
    return processed_data


def main():
    # 自定义CSS样式 - 科技感数智化深色主题
    st.markdown("""
    <style>
    /* CSS 变量定义 */
    :root {
        --bg-primary: #0a0e17;
        --bg-surface: #111827;
        --bg-surface-alt: #1a1f2e;
        --border-color: #1e293b;
        --border-glow: #06b6d4;
        --accent-primary: #06b6d4;
        --accent-secondary: #3b82f6;
        --text-primary: #f1f5f9;
        --text-secondary: #94a3b8;
        --text-muted: #64748b;
        --success: #10b981;
        --warning: #f59e0b;
        --error: #ef4444;
    }

    /* 全局样式 */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', Roboto, sans-serif;
    }

    /* 主背景 */
    .main .block-container {
        background-color: var(--bg-primary);
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    /* 主内容区 */
    .main .block-container > div:nth-child(2) {
        background-color: var(--bg-surface);
        border-radius: 12px;
        padding: 24px;
        border: 1px solid var(--border-color);
        margin: 0 10px;
        box-shadow: 0 4px 24px rgba(0, 0, 0, 0.3);
    }

    /* 顶部状态栏 - 渐变背景 + 发光顶线 */
    .top-status-bar {
        background: linear-gradient(135deg, var(--bg-surface) 0%, var(--bg-surface-alt) 100%);
        border-bottom: 1px solid var(--border-glow);
        padding: 16px 24px;
        margin: -2rem -2rem 2rem -2rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-radius: 12px 12px 0 0;
        position: relative;
        overflow: hidden;
    }
    .top-status-bar::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 2px;
        background: linear-gradient(90deg, transparent, var(--accent-primary), transparent);
    }

    /* 面包屑导航 */
    .breadcrumb {
        display: flex;
        align-items: center;
        gap: 8px;
        color: var(--text-muted);
        font-size: 14px;
    }

    .breadcrumb-item {
        color: var(--text-secondary);
        text-decoration: none;
    }

    .breadcrumb-separator {
        color: var(--text-muted);
    }

    /* 主标题 - 渐变文字 */
    .main-title {
        font-size: 22px;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 0;
        background: linear-gradient(135deg, var(--text-primary), var(--accent-primary));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    /* 侧边栏样式 */
    [data-testid="stSidebar"] {
        background-color: var(--bg-surface) !important;
        border-right: 1px solid var(--border-color);
        padding: 1rem 0.8rem;
    }

    [data-testid="stSidebar"] [data-testid="stScrollable"],
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"],
    [data-testid="stSidebar"] [data-testid="stContainer"] {
        background-color: transparent !important;
    }

    /* 侧边栏菜单项 */
    [data-testid="stSidebar"] [data-testid="stSelectbox"],
    [data-testid="stSidebar"] [data-testid="stRadio"],
    [data-testid="stSidebar"] [data-testid="stButton"] {
        margin-bottom: 1rem;
        padding: 0.8rem;
        border-radius: 8px;
        border: 1px solid var(--border-color);
        background-color: var(--bg-surface-alt);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
    }

    /* 侧边栏文字颜色 */
    [data-testid="stSidebar"] * {
        color: var(--text-primary) !important;
    }

    [data-testid="stSidebar"] .stRadio > div[label] {
        color: var(--text-primary) !important;
    }

    [data-testid="stSidebar"] label {
        color: var(--text-secondary) !important;
        font-weight: 500 !important;
    }

    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
        color: var(--text-primary) !important;
    }

    [data-testid="stSidebar"] hr {
        border-color: var(--border-color) !important;
    }

    /* 侧边栏标题 */
    .sidebar-title {
        font-size: 18px;
        font-weight: 700;
        color: var(--accent-primary);
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 0;
        margin-bottom: 12px;
        text-shadow: 0 0 12px rgba(6, 182, 212, 0.3);
    }

    /* 卡片通用样式 - 毛玻璃效果 */
    .module-card,
    .filter-section,
    .results-section {
        background: linear-gradient(135deg, var(--bg-surface) 0%, rgba(17, 24, 39, 0.8) 100%);
        backdrop-filter: blur(10px);
        border: 1px solid var(--border-color);
        border-radius: 12px;
        padding: 24px;
        margin-bottom: 16px;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .module-card:hover,
    .filter-section:hover,
    .results-section:hover {
        border-color: rgba(6, 182, 212, 0.3);
        box-shadow: 0 4px 20px rgba(6, 182, 212, 0.1);
    }

    .module-header,
    .results-header {
        font-size: 18px;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 16px;
        padding-bottom: 8px;
        border-bottom: 1px solid var(--border-color);
        display: flex;
        align-items: center;
        gap: 8px;
    }

    /* 仪表盘指标 - 发光数值显示 */
    .dashboard-metric {
        background: linear-gradient(180deg, var(--bg-surface) 0%, var(--bg-surface-alt) 100%);
        border: 1px solid var(--border-color);
        border-radius: 12px;
        padding: 20px 16px;
        text-align: center;
        position: relative;
        overflow: hidden;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .dashboard-metric::before {
        content: '';
        position: absolute;
        top: 0;
        left: 50%;
        transform: translateX(-50%);
        width: 60%;
        height: 2px;
        background: linear-gradient(90deg, transparent, var(--accent-primary), transparent);
        opacity: 0.6;
    }
    .dashboard-metric:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(6, 182, 212, 0.15);
        border-color: rgba(6, 182, 212, 0.3);
    }

    .metric-value {
        font-size: 28px;
        font-weight: 700;
        color: var(--accent-primary);
        text-shadow: 0 0 20px rgba(6, 182, 212, 0.3);
        letter-spacing: -0.5px;
    }

    .metric-label {
        font-size: 12px;
        color: var(--text-muted);
        margin-top: 6px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    /* 分页和操作区 */
    .pagination-section {
        background-color: var(--bg-surface);
        border-top: 1px solid var(--border-color);
        padding: 16px 20px;
        margin: 16px -20px -20px -20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        color: var(--text-secondary);
    }

    /* 按钮样式 */
    .stButton > button {
        border-radius: 8px;
        height: 40px;
        padding: 0 20px;
        border: 1px solid var(--border-color);
        background-color: var(--bg-surface-alt);
        color: var(--text-primary);
        font-weight: 500;
        transition: all 0.2s ease;
    }
    .stButton > button:hover {
        border-color: var(--accent-primary);
        box-shadow: 0 0 12px rgba(6, 182, 212, 0.2);
    }

    /* 状态指示器 - 脉冲圆点 */
    .status-indicator {
        display: flex;
        align-items: center;
        gap: 6px;
        color: var(--text-secondary);
        font-size: 14px;
    }
    .status-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background-color: var(--success);
        box-shadow: 0 0 8px rgba(16, 185, 129, 0.6);
        animation: pulse-dot 2s infinite;
    }
    .status-dot--inactive {
        background-color: var(--warning);
        box-shadow: 0 0 8px rgba(245, 158, 11, 0.6);
    }
    @keyframes pulse-dot {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.5; }
    }

    /* 表格样式 */
    [data-testid="stDataFrame"],
    .stDataFrame {
        border-radius: 8px !important;
        border: 1px solid var(--border-color) !important;
    }
    table {
        border-collapse: separate !important;
        border-spacing: 0 !important;
    }
    table thead th {
        background-color: var(--bg-surface-alt) !important;
        color: var(--accent-primary) !important;
        border-bottom: 1px solid var(--border-color) !important;
        font-weight: 600 !important;
    }
    table tbody tr {
        background-color: var(--bg-surface) !important;
        color: var(--text-primary) !important;
    }
    table tbody tr:nth-child(even) {
        background-color: var(--bg-surface-alt) !important;
    }
    table tbody tr:hover {
        background-color: rgba(6, 182, 212, 0.08) !important;
    }

    /* 输入框样式 */
    .stTextInput > div > div > input,
    .stSelectbox > div > div > input,
    .stNumberInput > div > div > input {
        background-color: var(--bg-surface-alt) !important;
        color: var(--text-primary) !important;
        border-radius: 8px !important;
        border: 1px solid var(--border-color) !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .stTextInput > div > div > input:focus,
    .stSelectbox > div > div > input:focus,
    .stNumberInput > div > div > input:focus {
        border-color: var(--accent-primary) !important;
        box-shadow: 0 0 0 2px rgba(6, 182, 212, 0.15) !important;
    }

    /* 标签页样式 */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        border-bottom: 1px solid var(--border-color);
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 20px;
        border-radius: 8px 8px 0 0;
        color: var(--text-secondary) !important;
        transition: all 0.2s ease;
    }
    .stTabs [data-baseweb="tab"]:hover {
        background-color: var(--bg-surface-alt);
        color: var(--text-primary) !important;
    }
    .stTabs [aria-selected="true"] {
        background-color: var(--bg-surface-alt) !important;
        color: var(--accent-primary) !important;
        border-bottom: 2px solid var(--accent-primary) !important;
    }

    /* Streamlit 原生组件适配 */
    .stProgress > div > div > div {
        background-color: var(--accent-primary) !important;
    }
    div[data-baseweb="slider"] > div > div {
        background-color: var(--accent-primary) !important;
    }

    /* 滚动条样式 */
    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }
    ::-webkit-scrollbar-track {
        background: var(--bg-surface);
        border-radius: 4px;
    }
    ::-webkit-scrollbar-thumb {
        background: var(--border-color);
        border-radius: 4px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: var(--text-muted);
    }

    /* 响应式调整 */
    @media (max-width: 768px) {
        .module-card, .filter-section, .results-section {
            padding: 16px;
        }

        .top-status-bar {
            padding: 12px 16px;
            flex-direction: column;
            gap: 8px;
            align-items: flex-start;
        }

        .main .block-container > div:nth-child(2) {
            margin: 0 5px;
        }

        .metric-value {
            font-size: 22px;
        }
    }
    </style>
    """, unsafe_allow_html=True)

    # 左侧导航栏
    with st.sidebar:
        st.markdown("""
<div class='sidebar-title'>
    <span class='sidebar-icon'>🧪</span>
    <span>北元化工物料平台</span>
</div>
""", unsafe_allow_html=True)

        st.markdown("---")

        # 主要功能模块
        st.markdown("### 🎯 主要功能")
        nav_options = {
            "🏠 首页概览": "overview",
            "🔍 物料对比": "comparison",
            "🧠 知识图谱": "knowledge",
            "📊 数据统计": "statistics"
        }

        # 功能选择
        selected_nav = st.radio(
            "选择功能模块",
            options=list(nav_options.keys()),
            format_func=lambda x: x
        )

        st.markdown("---")

        # 系统状态
        st.markdown("### ⚙️ 系统状态")
        st.write(f"**模型状态**: {'🟢 就绪' if TRANSFORMERS_AVAILABLE else '🔴 传统模式'}")

        st.markdown("---")

        # 用户信息
        st.markdown("### 👤 用户信息")
        st.write("**当前用户**: 北元化工管理员")
        st.write("**权限等级**: 系统管理员")

    # 顶部状态栏
    st.markdown(f"""
    <div class="top-status-bar">
        <div>
            <div class="main-title">北元化工物料相似度对比平台</div>
            <div class="breadcrumb">
                <span class="breadcrumb-item">首页</span>
                <span class="breadcrumb-separator">/</span>
                <span class="breadcrumb-item">{selected_nav}</span>
            </div>
        </div>
        <div>
            <span class='status-indicator'>
                <span class='status-dot{' status-dot--inactive' if not TRANSFORMERS_AVAILABLE else ''}'></span>
                {'高级功能可用' if TRANSFORMERS_AVAILABLE else '传统模式'}
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 主内容区域
    if selected_nav == "🏠 首页概览":
        # 首页概览
        st.markdown(f"<div class='module-header'>📊 系统概览</div>", unsafe_allow_html=True)

        # 仪表盘指标
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">127</div>
                <div class="metric-label">累计分析次数</div>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">243</div>
                <div class="metric-label">发现重复物料</div>
            </div>
            """, unsafe_allow_html=True)

        with col3:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">¥1.2M</div>
                <div class="metric-label">节约成本估算</div>
            </div>
            """, unsafe_allow_html=True)

        with col4:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">98%</div>
                <div class="metric-label">用户满意度</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")

        # 系统介绍
        st.markdown("<div class='module-header'>📋 平台介绍</div>", unsafe_allow_html=True)
        st.info("""
        **北元化工物料相似度对比平台**是一款专业的物料管理工具，旨在帮助您解决物料编码重复问题，
        提升物料管理效率，降低运营成本。

        **核心功能**:
        - 🔄 智能识别同物异名问题
        - 🔧 规格标准化处理
        - 🤖 混合算法架构
        - 📊 实时进度跟踪
        """)

        # 快速操作
        st.markdown("<div class='module-header'>⚡ 快速操作</div>", unsafe_allow_html=True)
        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("🔍 开始物料对比", use_container_width=True, type="primary"):
                st.rerun()

        with col2:
            template_data = {
                '大类编码': ['01', '01'],
                '大类名称': ['化工原料', '化工原料'],
                '中类编码': ['0101', '0101'],
                '中类名称': ['树脂', '树脂'],
                '小类编码': ['010101', '010101'],
                '小类名称': ['PVC树脂', 'PVC树脂'],
                '物料编码': ['M001', 'M002'],
                '物料名称': ['PVC树脂SG-5级', '工业级PVC树脂SG5型'],
                '计量单位': ['吨', '吨'],
                '物料长描述': ['PVC树脂SG-5级 工业用 质量标准GB/T 5761-2006', '工业级PVC树脂SG5型 符合国家标准']
            }
            template_df = pd.DataFrame(template_data)
            excel_data = to_excel(template_df)
            st.download_button(
                label="📄 下载模板",
                data=excel_data,
                file_name="北元物料导入模板.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )

        with col3:
            if st.button("📚 使用手册", use_container_width=True):
                st.info("使用手册将在新窗口中打开")

    elif selected_nav == "🔍 物料对比":
        # 物料对比主界面
        st.markdown("<div class='module-header'>🔍 物料相似度对比</div>", unsafe_allow_html=True)

        # 筛选与配置区
        with st.container():
            st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

            col1, col2 = st.columns([2, 1])

            with col1:
                # 模板下载
                st.markdown("### 📋 物料数据模板")
                st.info("请按照模板格式准备物料数据")

                template_data = {
                    '大类编码': ['01', '01'],
                    '大类名称': ['化工原料', '化工原料'],
                    '中类编码': ['0101', '0101'],
                    '中类名称': ['树脂', '树脂'],
                    '小类编码': ['010101', '010101'],
                    '小类名称': ['PVC树脂', 'PVC树脂'],
                    '物料编码': ['M001', 'M002'],
                    '物料名称': ['PVC树脂SG-5级', '工业级PVC树脂SG5型'],
                    '计量单位': ['吨', '吨'],
                    '物料长描述': ['PVC树脂SG-5级 工业用 质量标准GB/T 5761-2006', '工业级PVC树脂SG5型 符合国家标准']
                }
                template_df = pd.DataFrame(template_data)
                excel_data = to_excel(template_df)

                st.download_button(
                    label="📄 下载标准模板",
                    data=excel_data,
                    file_name="北元物料导入模板.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="secondary"
                )

            with col2:
                st.markdown("### 📁 上传数据")
                uploaded_file = st.file_uploader(
                    "上传物料Excel文件",
                    type=['xlsx', 'xls'],
                    accept_multiple_files=False,
                    help="支持 .xlsx 和 .xls 格式文件"
                )

            st.markdown("</div>", unsafe_allow_html=True)

            # 参数配置区
            if uploaded_file is not None:
                st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

                st.markdown("### ⚙️ 分析参数配置")

                col1, col2, col3 = st.columns(3)

                with col1:
                    # 计算方法选择
                    if TRANSFORMERS_AVAILABLE:
                        sim_method = st.radio(
                            "相似度计算方法",
                            ('传统方法（快速）', '高级方法（更准确）'),
                            help="高级方法使用中文预训练模型，准确度更高",
                            horizontal=True
                        )
                        use_advanced = sim_method == '高级方法（更准确）'

                        if st.button("ℹ️ 方法说明", key="method_info"):
                            st.info("""
                            **传统方法（快速）**:
                            - 基于TF-IDF + 余弦相似度
                            - 处理速度快
                            - 适合大批量数据

                            **高级方法（更准确）**:
                            - 使用中文预训练模型（BERT）
                            - 语义理解能力强
                            - 准确度更高
                            """)
                    else:
                        st.info("💡 如需更准确的相似度计算，请安装transformers库")
                        use_advanced = False

                with col2:
                    threshold = st.slider(
                        "相似度阈值",
                        min_value=0.0,
                        max_value=1.0,
                        value=0.7,
                        step=0.01,
                        help="只有相似度大于等于此值的物料对才会被输出"
                    )

                with col3:
                    st.markdown("#### 阈值参考")
                    if threshold >= 0.9:
                        st.write("🔍 **严格匹配**: 排除大部分相似物料")
                    elif threshold >= 0.7:
                        st.write("⚖️ **平衡匹配**: 合理识别相似物料")
                    else:
                        st.write("📝 **宽松匹配**: 可能包含更多潜在相似")

                st.markdown("</div>", unsafe_allow_html=True)

                # 读取上传的文件
                try:
                    df = pd.read_excel(uploaded_file)

                    # 数据预览
                    st.markdown("<div class='module-card'>", unsafe_allow_html=True)
                    st.markdown("### 📊 数据预览")

                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric(label="总记录数", value=len(df))
                    with col2:
                        st.metric(label="字段数量", value=len(df.columns))
                    with col3:
                        st.metric(label="内存占用", value=f"{df.memory_usage(deep=True).sum() / 1024:.1f} KB")

                    st.dataframe(df.head(), height=300, use_container_width=True)

                    # 验证必要字段
                    required_columns = ['大类编码', '大类名称', '中类编码', '中类名称', '小类编码', '小类名称', '物料编码', '物料名称', '计量单位', '物料长描述']
                    missing_cols = [col for col in required_columns if col not in df.columns]

                    if missing_cols:
                        st.error(f"❌ 缺少必要字段: {missing_cols}")
                        st.stop()
                    else:
                        st.success("✅ 必要字段齐全，可以进行相似度分析")

                    st.markdown("</div>", unsafe_allow_html=True)

                    # 分析执行按钮
                    if st.button("🚀 开始对比分析", type="primary", use_container_width=True):
                        # 显示进度条和状态
                        progress_bar = st.progress(0)
                        status_text = st.empty()
                        cancel_button = st.empty()

                        # 添加取消按钮
                        with cancel_button:
                            cancel_clicked = st.button("⏹️ 终止任务", type="secondary")

                        with st.spinner("正在计算物料相似度，请稍候..."):
                            try:
                                # 查找重复项 - 实现实时进度
                                duplicates = []
                                n = len(df)
                                total_comparisons = n * (n - 1) // 2
                                comparison_count = 0

                                # 如果用户点击了取消按钮，则终止任务
                                import time
                                for i in range(n):
                                    for j in range(i + 1, n):
                                        # 检查是否需要取消任务
                                        if cancel_clicked:
                                            st.warning("⚠️ 任务已被用户取消")
                                            break

                                        row_a = df.iloc[i]
                                        row_b = df.iloc[j]

                                        # 计算相似度
                                        sim_score = calculate_similarity(
                                            row_a.get('物料长描述', ''), row_b.get('物料长描述', ''),
                                            row_a.get('物料名称', ''), row_b.get('物料名称', ''),
                                            use_advanced=use_advanced
                                        )

                                        # 只保留相似度超过阈值的结果
                                        if sim_score >= threshold:
                                            duplicates.append({
                                                '物料编码A': row_a.get('物料编码', ''),
                                                '物料名称A': row_a.get('物料名称', ''),
                                                '物料长描述A': row_a.get('物料长描述', ''),
                                                '物料编码B': row_b.get('物料编码', ''),
                                                '物料名称B': row_b.get('物料名称', ''),
                                                '物料长描述B': row_b.get('物料长描述', ''),
                                                '整体相似度分数': round(sim_score, 4),
                                                '计算方法': '高级' if use_advanced and MODEL_LOADED_SUCCESSFULLY else '传统'
                                            })

                                        # 更新进度
                                        comparison_count += 1
                                        progress_percentage = int((comparison_count / total_comparisons) * 100)
                                        progress_bar.progress(progress_percentage, text=f"正在比较: {progress_percentage}% ({comparison_count}/{total_comparisons})")
                                        status_text.text(f"已找到 {len(duplicates)} 对相似物料")

                                        # 小暂停以允许界面更新和取消按钮响应
                                        time.sleep(0.001)

                                    # 如果已取消，跳出外层循环
                                    if cancel_clicked:
                                        break

                                if cancel_clicked:
                                    pass  # 已经处理过取消的情况
                                elif duplicates:
                                    st.success(f"✅ 找到 {len(duplicates)} 对相似物料")

                                    # 将结果转为DataFrame
                                    result_df = pd.DataFrame(duplicates)

                                    # 结果展示区
                                    st.markdown("<div class='results-section'>", unsafe_allow_html=True)
                                    st.markdown("<div class='results-header'>📈 分析结果</div>", unsafe_allow_html=True)

                                    # 显示统计摘要
                                    col1, col2, col3 = st.columns(3)
                                    with col1:
                                        avg_similarity = result_df['整体相似度分数'].mean()
                                        st.metric(label="平均相似度", value=f"{avg_similarity:.3f}")
                                    with col2:
                                        max_similarity = result_df['整体相似度分数'].max()
                                        st.metric(label="最高相似度", value=f"{max_similarity:.3f}")
                                    with col3:
                                        method_counts = result_df['计算方法'].value_counts()
                                        st.metric(label="使用方法", value=method_counts.index[0] if len(method_counts) > 0 else "传统")

                                    # 使用交互式表格显示结果
                                    st.dataframe(result_df, height=400, use_container_width=True)

                                    # 提供下载结果
                                    result_excel = to_excel(result_df)
                                    col1, col2 = st.columns(2)
                                    with col1:
                                        st.download_button(
                                            label="💾 下载分析结果",
                                            data=result_excel,
                                            file_name=f"北元物料相似度对比结果_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                            type="primary"
                                        )

                                    with col2:
                                        csv_result = result_df.to_csv(index=False, encoding='utf-8-sig')
                                        st.download_button(
                                            label="📋 下载CSV格式",
                                            data=csv_result,
                                            file_name=f"北元物料相似度对比结果_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                                            mime="text/csv",
                                            type="secondary"
                                        )

                                    # 显示相似度分布统计
                                    st.markdown("### 📊 分布统计")

                                    # 使用matplotlib创建图表
                                    col1, col2 = st.columns(2)

                                    with col1:
                                        # 相似度分数分布直方图
                                        fig, ax = plt.subplots(figsize=(8, 5), facecolor='#111827')
                                        ax.set_facecolor('#111827')
                                        ax.hist(result_df['整体相似度分数'], bins=20, edgecolor='#1e293b', color='#06b6d4', alpha=0.85)
                                        ax.set_xlabel('相似度分数', color='#94a3b8')
                                        ax.set_ylabel('数量', color='#94a3b8')
                                        ax.set_title('相似度分数分布', color='#f1f5f9', fontsize=14, fontweight='bold')
                                        ax.tick_params(colors='#94a3b8')
                                        for spine in ax.spines.values():
                                            spine.set_color('#1e293b')
                                        st.pyplot(fig)
                                        plt.close()  # 避免图表重叠

                                    with col2:
                                        # 按计算方法分类
                                        method_dist = result_df['计算方法'].value_counts()
                                        fig, ax = plt.subplots(figsize=(8, 5), facecolor='#111827')
                                        ax.set_facecolor('#111827')
                                        colors = ['#06b6d4', '#3b82f6', '#10b981']
                                        wedges, texts, autotexts = ax.pie(
                                            method_dist.values,
                                            labels=method_dist.index,
                                            autopct='%1.1f%%',
                                            colors=colors[:len(method_dist)],
                                            textprops={'color': '#94a3b8'}
                                        )
                                        for at in autotexts:
                                            at.set_color('#f1f5f9')
                                            at.set_fontweight('bold')
                                        ax.set_title('计算方法使用比例', color='#f1f5f9', fontsize=14, fontweight='bold')
                                        st.pyplot(fig)
                                        plt.close()  # 避免图表重叠

                                    st.markdown("</div>", unsafe_allow_html=True)

                                    # 分页和操作区
                                    st.markdown("<div class='pagination-section'>", unsafe_allow_html=True)
                                    st.markdown(f"共找到 {len(duplicates)} 条相似物料记录")
                                    st.markdown("</div>", unsafe_allow_html=True)

                                else:
                                    st.warning("⚠️ 未找到相似度达到阈值的物料对")
                                    st.info("建议调整相似度阈值或检查物料数据多样性")

                            except Exception as e:
                                st.error(f"❌ 分析过程中出现错误: {str(e)}")

                            finally:
                                # 清除进度条和状态信息
                                progress_bar.empty()
                                status_text.empty()
                                cancel_button.empty()

                except Exception as e:
                    st.error(f"❌ 读取Excel文件时出错: {str(e)}")

    elif selected_nav == "🧠 知识图谱":
        st.markdown("<div class='module-header'>🧠 知识图谱管理</div>", unsafe_allow_html=True)

        # 知识图谱功能选项卡
        tab1, tab2, tab3 = st.tabs(["📊 管理", "📥 导入", "✏️ 手动编辑"])

        with tab1:
            # 知识图谱展示区
            st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

            col1, col2, col3 = st.columns([2, 1, 1])

            with col1:
                st.markdown("### 📋 知识图谱概览")

            with col2:
                refresh_btn = st.button("🔄 刷新知识图谱", use_container_width=True)

            with col3:
                # 模板下载
                template_kg_data = get_kg_template_data()
                template_kg_df = pd.DataFrame(template_kg_data)
                excel_kg_data = to_excel(template_kg_df)
                st.download_button(
                    label="📄 下载模板",
                    data=excel_kg_data,
                    file_name="知识图谱导入模板.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )

            st.markdown("</div>", unsafe_allow_html=True)

            # 显示知识图谱信息
            st.markdown("<div class='module-card'>", unsafe_allow_html=True)

            kg = load_knowledge_graph()
            if kg and 'entities' in kg and 'relations' in kg:
                entity_count = len(kg['entities'])
                relation_count = len(kg['relations'])

                col1, col2 = st.columns(2)
                with col1:
                    st.metric("实体总数", entity_count)
                with col2:
                    st.metric("关系总数", relation_count)

                if entity_count > 0:
                    # 展示实体列表
                    st.markdown("#### 实体列表")
                    entities_list = []
                    for ent_id, ent_data in kg['entities'].items():
                        entities_list.append({
                            '实体ID': ent_id,
                            '实体名称': ent_data.get('name', ''),
                            '实体类型': ent_data.get('type', ''),
                            '属性数量': len(ent_data.get('attributes', {}))
                        })

                    entities_df = pd.DataFrame(entities_list)
                    st.dataframe(entities_df, use_container_width=True, height=300)

                    # 展示关系列表
                    if relation_count > 0:
                        st.markdown("#### 关系列表")
                        relations_list = []
                        for rel in kg['relations']:
                            relations_list.append({
                                '起始实体ID': rel.get('from', ''),
                                '关系类型': rel.get('type', ''),
                                '目标实体ID': rel.get('to', ''),
                                '关系强度': rel.get('strength', 0.5)
                            })

                        relations_df = pd.DataFrame(relations_list)
                        st.dataframe(relations_df, use_container_width=True, height=300)
                else:
                    st.info("知识图谱中暂无实体数据")
            else:
                st.info("当前没有加载的知识图谱数据")

            st.markdown("</div>", unsafe_allow_html=True)

        with tab2:
            # Excel导入区
            st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

            st.markdown("### 📤 Excel批量导入")
            st.info("请按照模板格式上传Excel文件，系统将自动解析并构建知识图谱")

            kg_excel_file = st.file_uploader(
                "上传知识图谱Excel文件",
                type=['xlsx', 'xls'],
                key="kg_excel_upload"
            )

            if kg_excel_file is not None:
                with st.spinner("正在解析Excel文件..."):
                    imported_kg = import_kg_from_excel(kg_excel_file)
                    if imported_kg:
                        save_knowledge_graph(imported_kg)
                        st.success(f"✅ 成功导入知识图谱！包含 {len(imported_kg['entities'])} 个实体和 {len(imported_kg['relations'])} 个关系")
                    else:
                        st.error("❌ Excel文件解析失败，请检查文件格式")

            st.markdown("</div>", unsafe_allow_html=True)

            # JSON文件导入区
            st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

            st.markdown("### 📁 JSON文件导入")
            st.info("如果您已有JSON格式的知识图谱数据，可以直接上传")

            kg_json_file = st.file_uploader(
                "上传知识图谱JSON文件",
                type=['json'],
                key="kg_json_upload"
            )

            if kg_json_file is not None:
                try:
                    kg_data = json.load(kg_json_file)
                    save_knowledge_graph(kg_data)
                    st.success("✅ 知识图谱JSON文件已成功导入")
                except Exception as e:
                    st.error(f"❌ JSON文件解析失败: {str(e)}")

            st.markdown("</div>", unsafe_allow_html=True)

        with tab3:
            # 手动编辑区
            st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

            st.markdown("### ✏️ 手动编辑知识图谱")

            kg = load_knowledge_graph()

            col1, col2 = st.columns(2)

            with col1:
                st.markdown("#### 添加实体")

                with st.form("add_entity_form"):
                    entity_id = st.text_input("实体ID", placeholder="如: ENT001")
                    entity_name = st.text_input("实体名称", placeholder="如: PVC树脂SG-5级")
                    entity_type = st.selectbox("实体类型", ["物料", "设备", "配件", "原料", "其他"])
                    entity_attrs = st.text_area("实体属性(JSON格式)", placeholder='{"规格": "SG-5", "用途": "工业"}', height=100)

                    if st.form_submit_button("➕ 添加实体"):
                        if entity_id and entity_name:
                            try:
                                attrs_dict = json.loads(entity_attrs) if entity_attrs else {}

                                if 'entities' not in kg:
                                    kg['entities'] = {}

                                kg['entities'][entity_id] = {
                                    'name': entity_name,
                                    'type': entity_type,
                                    'attributes': attrs_dict
                                }

                                save_knowledge_graph(kg)
                                st.success(f"✅ 实体 '{entity_name}' 已添加")
                            except json.JSONDecodeError:
                                st.error("❌ 属性格式不正确，请使用有效的JSON格式")
                        else:
                            st.error("❌ 请填写实体ID和实体名称")

            with col2:
                st.markdown("#### 添加关系")

                if 'entities' in kg and kg['entities']:
                    entity_ids = list(kg['entities'].keys())

                    with st.form("add_relation_form"):
                        from_ent = st.selectbox("起始实体", entity_ids, format_func=lambda x: f"{x} - {kg['entities'][x]['name']}")
                        relation_type = st.text_input("关系类型", placeholder="如: 同类物料")
                        to_ent = st.selectbox("目标实体", entity_ids, format_func=lambda x: f"{x} - {kg['entities'][x]['name']}")
                        strength = st.slider("关系强度", 0.0, 1.0, 0.5)

                        if st.form_submit_button("🔗 添加关系"):
                            if 'relations' not in kg:
                                kg['relations'] = []

                            new_relation = {
                                'from': from_ent,
                                'to': to_ent,
                                'type': relation_type,
                                'strength': strength
                            }

                            kg['relations'].append(new_relation)
                            save_knowledge_graph(kg)
                            st.success(f"✅ 关系 '{relation_type}' 已添加")
                else:
                    st.info("请先添加实体")

            st.markdown("</div>", unsafe_allow_html=True)

            # 删除功能
            st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

            st.markdown("#### 🗑️ 删除操作")

            if 'entities' in kg and kg['entities']:
                col1, col2 = st.columns(2)

                with col1:
                    entity_to_delete = st.selectbox("选择要删除的实体", list(kg['entities'].keys()), format_func=lambda x: f"{x} - {kg['entities'][x]['name']}")
                    if st.button("🗑️ 删除实体", type="secondary"):
                        # 删除实体及其相关关系
                        del kg['entities'][entity_to_delete]

                        # 也要删除涉及该实体的关系
                        kg['relations'] = [rel for rel in kg['relations']
                                          if rel['from'] != entity_to_delete and rel['to'] != entity_to_delete]

                        save_knowledge_graph(kg)
                        st.success(f"✅ 实体 '{entity_to_delete}' 及其关系已删除")

                with col2:
                    if 'relations' in kg and kg['relations']:
                        # 为每个关系生成显示文本
                        relation_options = []
                        for i, rel in enumerate(kg['relations']):
                            from_name = kg['entities'].get(rel['from'], {}).get('name', rel['from'])
                            to_name = kg['entities'].get(rel['to'], {}).get('name', rel['to'])
                            relation_desc = f"{from_name} → {rel['type']} → {to_name} (强度: {rel['strength']})"
                            relation_options.append((relation_desc, i))

                        if relation_options:
                            selected_rel_desc, selected_rel_idx = st.selectbox(
                                "选择要删除的关系",
                                relation_options,
                                format_func=lambda x: x[0]
                            )
                            if st.button("🗑️ 删除关系", type="secondary"):
                                del kg['relations'][selected_rel_idx]
                                save_knowledge_graph(kg)
                                st.success("✅ 关系已删除")
                        else:
                            st.info("当前没有关系可删除")
                    else:
                        st.info("当前没有关系可删除")
            else:
                st.info("当前没有实体可删除")

            st.markdown("</div>", unsafe_allow_html=True)

    elif selected_nav == "📊 数据统计":
        st.markdown("<div class='module-header'>📊 平台使用统计</div>", unsafe_allow_html=True)

        # 统计指标区
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">127</div>
                <div class="metric-label">累计分析次数</div>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">243</div>
                <div class="metric-label">发现重复物料</div>
            </div>
            """, unsafe_allow_html=True)

        with col3:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">¥1.2M</div>
                <div class="metric-label">节约成本估算</div>
            </div>
            """, unsafe_allow_html=True)

        with col4:
            st.markdown("""
            <div class="dashboard-metric">
                <div class="metric-value">98%</div>
                <div class="metric-label">用户满意度</div>
            </div>
            """, unsafe_allow_html=True)

        # 图表区
        st.markdown("<div class='module-card'>", unsafe_allow_html=True)

        # 使用历史图
        st.markdown("#### 📈 分析趋势")
        dates = pd.date_range(start="2023-01-1", periods=30, freq='D')
        values = np.random.randint(5, 50, size=30).cumsum()
        chart_data = pd.DataFrame({'日期': dates, '分析次数': values})

        fig, ax = plt.subplots(figsize=(12, 6), facecolor='#111827')
        ax.set_facecolor('#111827')
        ax.plot(chart_data['日期'], chart_data['分析次数'], marker='o', color='#06b6d4', linewidth=2.5, markersize=6, markerfacecolor='#3b82f6', markeredgecolor='#111827', markeredgewidth=1.5)
        ax.fill_between(chart_data['日期'], chart_data['分析次数'], alpha=0.1, color='#06b6d4')
        ax.set_title('近期分析活动趋势', fontsize=16, fontweight='bold', pad=20, color='#f1f5f9')
        ax.set_xlabel('日期', fontsize=12, color='#94a3b8')
        ax.set_ylabel('分析次数', fontsize=12, color='#94a3b8')
        ax.tick_params(colors='#94a3b8')
        ax.grid(True, linestyle='--', alpha=0.3, color='#1e293b')
        for spine in ax.spines.values():
            spine.set_color('#1e293b')
        st.pyplot(fig)
        plt.close()  # 避免图表重叠

        st.markdown("</div>", unsafe_allow_html=True)

        # 详细统计区
        st.markdown("<div class='module-card'>", unsafe_allow_html=True)

        st.markdown("#### 📊 详细统计信息")

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("##### 📅 时间维度统计")
            time_stats = pd.DataFrame({
                '统计项': ['本月分析次数', '本周分析次数', '今日分析次数', '平均每日分析'],
                '数值': [np.random.randint(15, 30), np.random.randint(3, 8), np.random.randint(1, 3), 2.5]
            })
            st.dataframe(time_stats, hide_index=True, use_container_width=True)

        with col2:
            st.markdown("##### 🏷️ 类型维度统计")
            type_stats = pd.DataFrame({
                '物料类型': ['化学品', '设备', '配件', '原料'],
                '分析占比': ['35%', '25%', '20%', '20%']
            })
            st.dataframe(type_stats, hide_index=True, use_container_width=True)

        st.markdown("</div>", unsafe_allow_html=True)

    # 页面底部信息
    st.markdown("---")
    st.markdown("**北元化工物料相似度对比平台** | 专业解决物料编码重复问题 | 版权所有 © 2023-2026")


if __name__ == "__main__":
    main()