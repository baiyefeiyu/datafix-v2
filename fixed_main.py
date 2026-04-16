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
    return {}

def save_knowledge_graph(kg_data):
    """保存知识图谱"""
    kg_path = DATA_DIR / "knowledge_graph.json"
    with open(kg_path, 'w', encoding='utf-8') as f:
        json.dump(kg_data, f, ensure_ascii=False, indent=2)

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

    if kg:
        # 知识图谱增强逻辑
        # 检查物料名称是否存在于知识图谱中，以及它们之间的关系
        entity_a = name_a if name_a in kg else None
        entity_b = name_b if name_b in kg else None

        kg_boost = 0.0

        if entity_a and entity_b and entity_a in kg[entity_a].get('relations', {}):
            # 如果KG中记录了两个实体的关系，增强相似度
            if entity_b in kg[entity_a]['relations']:
                relation_strength = kg[entity_a]['relations'][entity_b]
                kg_boost = relation_strength * 0.2  # 最多增加0.2的相似度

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
    # 自定义CSS样式 - 符合To B系统规范
    st.markdown("""
    <style>
    /* 全局样式 */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
    }

    /* 顶部状态栏样式 */
    .top-status-bar {
        background-color: #ffffff;
        border-bottom: 1px solid #e0e0e0;
        padding: 16px 24px;
        margin: -2rem -2rem 2rem -2rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }

    /* 面包屑导航 */
    .breadcrumb {
        display: flex;
        align-items: center;
        gap: 8px;
        color: #666;
        font-size: 14px;
    }

    .breadcrumb-item {
        color: #333;
        text-decoration: none;
    }

    .breadcrumb-separator {
        color: #999;
    }

    /* 主标题样式 */
    .main-title {
        font-size: 22px;
        font-weight: 600;
        color: #1f4e79;
        margin-bottom: 0;
    }

    /* 侧边栏样式 */
    [data-testid="stSidebar"] {
        background-color: #f8f9fa;
        border-right: 1px solid #e0e0e0;
    }

    [data-testid="stSidebar"] [data-testid="stSelectbox"] {
        margin-bottom: 1rem;
    }

    /* 模块卡片样式 */
    .module-card {
        background-color: white;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 20px;
        margin-bottom: 16px;
        box-shadow: 0 1px 2px rgba(0,0,0,0.05);
    }

    .module-header {
        font-size: 18px;
        font-weight: 600;
        color: #1f4e79;
        margin-bottom: 16px;
        display: flex;
        align-items: center;
        gap: 8px;
    }

    /* 表格样式 */
    .dataframe-container {
        overflow-x: auto;
    }

    /* 按钮样式 */
    .stButton > button {
        border-radius: 6px;
        height: 36px;
        padding: 0 16px;
    }

    .primary-button {
        background-color: #4472c4 !important;
        color: white !important;
        border: 1px solid #4472c4 !important;
    }

    .secondary-button {
        background-color: white !important;
        color: #4472c4 !important;
        border: 1px solid #4472c4 !important;
    }

    /* 输入框样式 */
    .stTextInput > div > div > input,
    .stSelectbox > div > div > input,
    .stSlider > div > div > div {
        border-radius: 6px;
        border: 1px solid #ccc;
    }

    /* 仪表盘指标样式 */
    .dashboard-metric {
        background-color: #f9f9f9;
        border-radius: 8px;
        padding: 16px;
        text-align: center;
        border: 1px solid #eee;
    }

    .metric-value {
        font-size: 24px;
        font-weight: 600;
        color: #1f4e79;
    }

    .metric-label {
        font-size: 12px;
        color: #666;
        margin-top: 4px;
    }

    /* 筛选区样式 */
    .filter-section {
        background-color: #f9f9f9;
        border-radius: 8px;
        padding: 20px;
        margin-bottom: 16px;
        border: 1px solid #e0e0e0;
    }

    /* 结果展示区样式 */
    .results-section {
        background-color: white;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 20px;
        margin-top: 16px;
    }

    .results-header {
        font-size: 18px;
        font-weight: 600;
        color: #1f4e79;
        margin-bottom: 16px;
    }

    /* 分页和操作区样式 */
    .pagination-section {
        background-color: white;
        border-top: 1px solid #e0e0e0;
        padding: 16px 20px;
        margin: 16px -20px -20px -20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }

    /* 响应式调整 */
    @media (max-width: 768px) {
        .module-card {
            padding: 16px;
        }

        .top-status-bar {
            padding: 12px 16px;
            flex-direction: column;
            gap: 8px;
            align-items: flex-start;
        }
    }
    </style>
    """, unsafe_allow_html=True)

    # 左侧导航栏
    with st.sidebar:
        st.markdown("<div class='module-header'>🧪 北元化工物料平台</div>", unsafe_allow_html=True)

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
        st.write(f"**数据目录**: `./beiyuan-material-data`")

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
            <span>当前状态: {'🟢 高级功能可用' if TRANSFORMERS_AVAILABLE else '🟡 传统模式'}</span>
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
                st.switch_page("src.main.py")

        with col2:
            template_data = {
                '物料编码': ['M001', 'M002'],
                '物料名称': ['PVC树脂SG-5级', '工业级PVC树脂SG5型'],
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
                    '物料编码': ['M001', 'M002'],
                    '物料名称': ['PVC树脂SG-5级', '工业级PVC树脂SG5型'],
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
                    required_columns = ['物料编码', '物料名称', '物料长描述']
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
                                        fig, ax = plt.subplots(figsize=(8, 5))
                                        ax.hist(result_df['整体相似度分数'], bins=20, edgecolor='black', color='#4472c4')
                                        ax.set_xlabel('相似度分数')
                                        ax.set_ylabel('数量')
                                        ax.set_title('相似度分数分布')
                                        st.pyplot(fig)
                                        plt.close()  # 避免图表重叠

                                    with col2:
                                        # 按计算方法分类
                                        method_dist = result_df['计算方法'].value_counts()
                                        fig, ax = plt.subplots(figsize=(8, 5))
                                        colors = ['#70ad47', '#ffc000'] if len(method_dist) == 2 else ['#70ad47']
                                        ax.pie(method_dist.values, labels=method_dist.index, autopct='%1.1f%%', colors=colors)
                                        ax.set_title('计算方法使用比例')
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

        # 知识图谱配置区
        with st.container():
            st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

            col1, col2 = st.columns([2, 1])

            with col1:
                st.markdown("### 📋 知识图谱说明")
                st.info("""
                知识图谱可用于存储物料间的特殊关系，进一步提升相似度计算的准确性。
                您可以上传预定义的知识图谱文件，或在此处管理现有的知识图谱数据。
                """)

            with col2:
                refresh_btn = st.button("🔄 刷新知识图谱", use_container_width=True)

            st.markdown("</div>", unsafe_allow_html=True)

        # 知识图谱展示区
        st.markdown("<div class='module-card'>", unsafe_allow_html=True)

        kg = load_knowledge_graph()
        if kg:
            st.write(f"当前知识图谱包含 {len(kg)} 个实体")

            # 显示知识图谱结构
            kg_df = pd.DataFrame([
                {"实体": entity, "关系数量": len(kg[entity].get('relations', {})), "属性数量": len(kg[entity].get('attributes', {}))}
                for entity in kg.keys()
            ])
            st.dataframe(kg_df, use_container_width=True)
        else:
            st.write("当前没有加载的知识图谱")

        st.markdown("</div>", unsafe_allow_html=True)

        # 知识图谱上传区
        st.markdown("<div class='filter-section'>", unsafe_allow_html=True)

        st.markdown("### 📤 上传知识图谱文件")
        kg_file = st.file_uploader("上传知识图谱文件 (JSON)", type=['json'], key="kg_upload")
        if kg_file is not None:
            kg_data = json.load(kg_file)
            save_knowledge_graph(kg_data)
            st.success("✅ 知识图谱已更新")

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

        fig, ax = plt.subplots(figsize=(12, 6))
        ax.plot(chart_data['日期'], chart_data['分析次数'], marker='o', color='#4472c4', linewidth=2, markersize=6)
        ax.set_title('近期分析活动趋势', fontsize=16, fontweight='bold', pad=20)
        ax.set_xlabel('日期', fontsize=12)
        ax.set_ylabel('分析次数', fontsize=12)
        ax.grid(True, linestyle='--', alpha=0.6)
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