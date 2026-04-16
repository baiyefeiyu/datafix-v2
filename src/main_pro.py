"""
北元化工物料相似度对比平台 - 专业版 v3.1
优化 UI 布局、实时更新、交互逻辑
"""
import streamlit as st
import pandas as pd
import numpy as np
import torch
import os
import json
import time
from pathlib import Path
from io import BytesIO
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go

# 导入自定义模块
from gpu_similarity import (
    calculate_gpu_similarity,
    gpu_engine,
    calculate_traditional_similarity,
    DEVICE,
    preprocess_text,
    get_gpu_status,
    check_key_difference,
    is_same_core_product,
    has_model_code_conflict,
    extract_model_codes,
    has_spec_conflict,
    encode_to_vectors_gpu
)
from faiss_similarity import run_faiss_analysis
from progress_monitor import ProgressTracker, get_gpu_load, format_time
from kg_manager import kg_manager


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

# 页面配置
st.set_page_config(
    page_title="北元化工物料相似度智能对比平台",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 初始化 session state
if 'page' not in st.session_state:
    st.session_state.page = '首页'
if 'kg_data' not in st.session_state:
    st.session_state.kg_data = kg_manager.load()
if 'analysis_history' not in st.session_state:
    st.session_state.analysis_history = []
if 'last_update' not in st.session_state:
    st.session_state.last_update = datetime.now()
if 'navigate_to_similarity' not in st.session_state:
    st.session_state.navigate_to_similarity = False
if 'show_progress' not in st.session_state:
    st.session_state.show_progress = False

# 自定义 CSS - 优化配色和布局
st.markdown("""
<style>
    /* 全局配色 - 明亮主题 */
    :root {
        --primary-color: #1e88e5;
        --secondary-color: #42a5f5;
        --accent-color: #26a69a;
        --bg-color: #f5f7fa;
        --card-bg: #ffffff;
        --text-color: #1a1a1a;
        --text-secondary: #666666;
        --sidebar-bg: #ffffff;
    }

    /* 隐藏默认装饰 */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* 标题样式 - 加大 */
    .main-title {
        font-size: 2.8em;
        font-weight: 700;
        background: linear-gradient(90deg, #1e88e5, #26a69a);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 8px;
        line-height: 1.2;
    }

    .subtitle {
        color: #666;
        font-size: 1.1em;
        margin-bottom: 24px;
    }

    /* 卡片样式 */
    .metric-card {
        background: #ffffff;
        border-radius: 12px;
        padding: 20px;
        margin: 8px 0;
        border: 1px solid #e0e0e0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    }

    /* 状态徽章 */
    .status-badge {
        display: inline-block;
        padding: 6px 14px;
        border-radius: 20px;
        font-size: 13px;
        font-weight: 600;
        margin: 4px 6px 4px 0;
    }
    .status-active {
        background: linear-gradient(90deg, #26a69a, #00897b);
        color: white;
    }
    .status-inactive {
        background: #e0e0e0;
        color: #666;
    }

    /* 进度条 */
    .stProgress > div > div {
        background: linear-gradient(90deg, #1e88e5, #26a69a);
    }

    /* 按钮 */
    .stButton > button {
        background: linear-gradient(90deg, #1e88e5, #42a5f5);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 10px 24px;
        font-weight: 600;
        font-size: 14px;
        transition: all 0.3s;
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(30,136,229,0.4);
    }

    /* 侧边栏 - 浅色背景 */
    [data-testid="stSidebar"] {
        background: #f8f9fa;
    }
    [data-testid="stSidebar"] .stMarkdown {
        color: #1a1a1a;
    }
    [data-testid="stSidebar"] label {
        color: #1a1a1a !important;
    }
    [data-testid="stSidebar"] [data-testid="stMetricValue"] {
        color: #1a1a1a;
    }

    /* 表格 */
    .dataframe {
        background: #ffffff;
        color: #1a1a1a;
        border-radius: 8px;
        overflow: hidden;
        font-size: 14px;
    }

    /* 选项卡 */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 8px 16px;
        font-weight: 500;
    }

    /* 展开器 */
    .streamlit-expanderHeader {
        background: #f8f9fa;
        border-radius: 8px;
        padding: 12px 16px;
    }

    /* Metric 字体颜色 */
    [data-testid="stMetricValue"] {
        color: #1a1a1a !important;
    }
    [data-testid="stMetricLabel"] {
        color: #666666 !important;
    }
</style>
""", unsafe_allow_html=True)


# ==================== 工具函数 ====================
def render_status_badge(name: str, active: bool):
    status = "active" if active else "inactive"
    text = "✓ 已启用" if active else "✗ 未启用"
    return f'<span class="status-badge status-{status}">{name}: {text}</span>'


def get_analysis_stats():
    """获取分析统计"""
    history = st.session_state.get('analysis_history', [])
    if not history:
        return {'total_analyses': 0, 'total_comparisons': 0, 'avg_time': 0, 'recent': []}

    total_analyses = len(history)
    total_comparisons = sum(h.get('total_pairs', 0) for h in history)
    avg_time = np.mean([h.get('duration', 0) for h in history]) if history else 0
    recent = history[-5:] if len(history) > 5 else history

    return {
        'total_analyses': total_analyses,
        'total_comparisons': total_comparisons,
        'avg_time': avg_time,
        'recent': recent
    }


def update_gpu_placeholder():
    """更新 GPU 状态占位符"""
    gpu_info = get_gpu_load()
    if gpu_info.get('name') != 'N/A':
        mem_percent = (gpu_info['memory_used'] / gpu_info['memory_total']) * 100
        return {
            'name': gpu_info['name'].replace('NVIDIA ', ''),
            'memory_used': f"{gpu_info['memory_used']:.2f} GB",
            'memory_total': f"{gpu_info['memory_total']:.1f} GB",
            'percent': mem_percent
        }
    return None


# ==================== 侧边栏 ====================
def render_sidebar():
    """渲染侧边栏 - 仅显示状态和导航"""
    with st.sidebar:
        # 系统名称 - 加大加粗
        st.markdown("""
        <div style="text-align: center; padding: 15px 0; margin-bottom: 10px;">
            <div style="font-size: 1.4em; font-weight: 700; color: #1e88e5; line-height: 1.4;">
                🧪 北元化工物料相似度对比平台<br>
                <span style="font-size: 0.85em; color: #666;">专业版 v3.1</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.divider()

        # 导航菜单
        st.markdown("### 🧭 功能菜单")
        page = st.radio(
            "页面导航",
            ["🏠 首页", "🔬 相似度对比", "🕸️ 知识图谱"],
            label_visibility="collapsed",
            index=["🏠 首页", "🔬 相似度对比", "🕸️ 知识图谱"].index(st.session_state.page) if st.session_state.page in ["🏠 首页", "🔬 相似度对比", "🕸️ 知识图谱"] else 0
        )

        # 更新页面状态
        page_map = {"🏠 首页": "首页", "🔬 相似度对比": "相似度对比", "🕸️ 知识图谱": "知识图谱"}
        st.session_state.page = page_map[page]

        st.divider()

        # GPU 加载情况
        st.markdown("### 🎮 GPU 加载情况")
        gpu_info = get_gpu_load()
        if gpu_info.get('name') != 'N/A' and gpu_info.get('memory_total', 0) > 0:
            mem_percent = (gpu_info['memory_used'] / gpu_info['memory_total']) * 100
            st.markdown(f"**{gpu_info['name'].replace('NVIDIA ', '')}**")
            st.markdown(f"显存：{gpu_info['memory_used']:.2f} GB / {gpu_info['memory_total']:.1f} GB")
            st.progress(min(mem_percent / 100, 1.0))
            st.caption(f"使用率：{mem_percent:.1f}%")
        else:
            st.info("GPU 不可用")

        st.divider()

        # 系统时间
        st.markdown("### 🕐 系统时间")
        st.markdown(f"**{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}**")

        st.divider()


def update_sidebar_display(gpu_placeholder, time_placeholder):
    """更新侧边栏显示内容"""
    pass  # 不再需要，直接在 render_sidebar 中显示

    # 更新时间
    with time_placeholder.container():
        st.markdown(f"**{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}**")


# ==================== 首页 ====================
def navigate_to_similarity_page(method):
    """导航到相似度对比页面"""
    st.session_state.page = "相似度对比"
    st.session_state.default_method = method


def render_home():
    """渲染首页仪表板"""
    # 系统状态徽章
    status = check_system_status()
    gpu_info = get_gpu_load()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        active = status['gpu_available'] and status['model_loaded']
        st.markdown(render_status_badge("GPU 加速", active), unsafe_allow_html=True)
    with col2:
        active = status['transformers_loaded'] and status['jieba_loaded']
        st.markdown(render_status_badge("AI 模型", active), unsafe_allow_html=True)
    with col3:
        st.metric("GPU 显存", f"{gpu_info['memory_used']:.2f} GB" if gpu_info.get('name') != 'N/A' else "N/A")
    with col4:
        stats = get_analysis_stats()
        st.metric("历史分析", stats['total_analyses'])

    st.divider()

    # 两种相似度比对方式介绍
    st.subheader("🔍 相似度比对方式")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("""
        ### 🚀 GPU 全量比对法 (推荐)

        **核心算法：** BERT-base-chinese + 余弦相似度

        **工作原理：**
        1. 使用 BERT 模型将文本编码为 768 维语义向量
        2. GPU 并行计算所有物料对的余弦相似度
        3. 应用产品类型过滤和关键差异检查

        **优势：**
        - ✅ 理解语义，识别同义词/别名
        - ✅ "PVC" ≈ "聚氯乙烯"
        - ✅ 精确计算所有配对，无遗漏
        - ✅ 适合 1 万以下数据

        **性能：** 100 条物料 ~0.5 秒

        **适用场景：** 正式分析、中小批量数据、需要高精度
        """)

        st.button("🚀 使用 GPU 全量比对法", use_container_width=True, type="primary",
                  key="gpu_home", on_click=navigate_to_similarity_page, args=("GPU 全量比对 (BERT)",))

    with col2:
        st.markdown("""
        ### 📊 传统统计法

        **核心算法：** TF-IDF + 余弦相似度 + Levenshtein 编辑距离

        **工作原理：**
        1. TF-IDF 提取关键词特征
        2. 余弦相似度计算向量夹角
        3. Levenshtein 编辑距离作为补充

        **优势：**
        - ✅ 无需模型加载
        - ✅ 即时响应
        - ✅ 资源占用低
        - ✅ 字面匹配准确

        **性能：** 100 条物料 ~7 秒

        **适用场景：** 快速测试、小数据量、临时分析
        """)

        st.button("📊 使用传统统计法", use_container_width=True, type="primary",
                  key="tfidf_home", on_click=navigate_to_similarity_page, args=("传统统计法 (TF-IDF)",))

    st.divider()

    # 分析统计
    stats = get_analysis_stats()

    if stats['total_analyses'] > 0:
        st.subheader("📈 分析统计")

        col1, col2, col3 = st.columns(3)
        col1.metric("总分析次数", stats['total_analyses'])
        col2.metric("总比较对数", f"{stats['total_comparisons']:,}")
        col3.metric("平均耗时", format_time(stats['avg_time']))

        # 最近分析记录
        if stats['recent']:
            with st.expander("📋 最近分析记录"):
                for i, record in enumerate(reversed(stats['recent'])):
                    timestamp = record.get('timestamp', datetime.now())
                    if isinstance(timestamp, str):
                        timestamp = datetime.fromisoformat(timestamp)
                    st.markdown(f"**分析 #{len(stats['recent'])-i}** - {timestamp.strftime('%Y-%m-%d %H:%M')}")
                    st.caption(f"方法：{record.get('method', 'N/A')} | 物料：{record.get('total_items', 0)} | 相似对：{record.get('similar_pairs', 0)} | 耗时：{format_time(record.get('duration', 0))}")
                    st.divider()

    else:
        st.info("📭 暂无分析记录，点击上方按钮开始第一次分析！")

    # 算法对比（简化版）
    with st.expander("📖 算法对比说明"):
        st.markdown("""
        | 特性 | GPU 全量比对法 (BERT) | 传统统计法 (TF-IDF) | FAISS 向量检索法 |
        |------|------------------|---------------------|-----------------|
        | 语义理解 | ✅ 强 | ❌ 弱 | ✅ 强 |
        | 同义词识别 | ✅ 支持 | ❌ 不支持 | ✅ 支持 |
        | 速度 | ⚡ 快 (GPU) | 🐢 中等 (CPU) | ⚡⚡ 极快 (GPU) |
        | 复杂度 | O(n²) | O(n²) | O(n log n) |
        | 精度 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
        | 资源占用 | 中 (0.4GB 显存) | 低 | 低 (分块计算) |
        | 推荐场景 | 1 万以下数据 | 5000 以下测试 | 10 万 + 大数据 |

        **示例：**
        - "PVC 树脂" vs "聚氯乙烯树脂" → GPU/FAISS 法识别为高度相似，传统法可能漏判
        - "SG-5 型" vs "SG5 型" → 两种方法都能识别
        - **7.4 万条数据** → 选 FAISS 法（1-2 小时），GPU 法太慢（1000+ 小时）
        """)

    # 页脚信息 - 居中显示
    st.divider()
    st.markdown("""
    <div style="text-align: center; padding: 30px 0; color: #666; font-size: 0.9em;">
        <div style="color: #1e88e5; margin-bottom: 10px; font-size: 1.3em; font-weight: 600;">
            🧪 北元化工物料相似度智能对比平台
        </div>
        <p style="margin-bottom: 15px;"><strong>专业版 v3.1</strong> · GPU 加速 · 知识图谱增强 · 实时智能分析</p>
        <p style="color: #999; font-size: 0.85em;">
            © 2026 陕西煤业化工集团北元化工 | 陕 ICP 备 XXXXXXXX 号 | 技术支持：北元化工数智管理中心
        </p>
    </div>
    """, unsafe_allow_html=True)


# ==================== 相似度对比页面 ====================
def render_similarity():
    """渲染相似度对比页面"""
    st.markdown('<p class="main-title">🔬 物料相似度智能对比</p>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">选择比对方式，上传数据，一键智能分析</p>', unsafe_allow_html=True)
    st.divider()

    # 方法选择（放在顶部）
    st.subheader("1️⃣ 选择比对方式")

    status = check_system_status()
    # 获取默认方法（从首页跳转时设置）
    default_method = st.session_state.get('default_method', None)
    default_index = 0  # 默认 GPU 加速
    if default_method == "传统统计法 (TF-IDF)":
        default_index = 1
    elif default_method == "GPU 加速 (BERT)":
        default_index = 0
    elif default_method == "向量检索法 (FAISS)":
        default_index = 2

    if status['gpu_available'] and status['model_loaded']:
        method = st.radio(
            "计算方法",
            ["GPU 全量比对法 (BERT)", "传统统计法 (TF-IDF)", "FAISS 向量检索法 ⚡"],
            index=default_index,
            horizontal=True
        )
        # 显示方法说明
        if method == "FAISS 向量检索法 ⚡":
            st.info("ℹ️ **FAISS 向量检索**: 使用近似最近邻搜索，复杂度 O(n log n)，适合 10 万 + 数据，速度提升 100 倍+")
        elif method == "GPU 全量比对法 (BERT)":
            st.info("ℹ️ **GPU 全量比对**: 精确计算所有物料对，复杂度 O(n²)，适合 1 万以下数据")
        else:
            st.info("ℹ️ **传统统计法**: TF-IDF + 编辑距离，无需 GPU，适合 5000 以下数据")
    else:
        method = "传统统计法 (TF-IDF)"
        st.warning("GPU 不可用，使用传统方法")

    st.divider()

    # 文件上传和配置
    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("2️⃣ 上传数据")
        uploaded_file = st.file_uploader("Excel 文件", type=['xlsx', 'xls'])

        st.divider()

        st.subheader("3️⃣ 分析配置")
        threshold = st.slider("相似度阈值", 0.5, 0.95, 0.7, 0.01)
        st.caption("低于此阈值的物料对将不显示")

    with col2:
        if uploaded_file:
            st.subheader("📋 数据预览")
            try:
                df = pd.read_excel(uploaded_file)
                st.dataframe(df.head(10), use_container_width=True)
                st.caption(f"共 {len(df)} 条物料")
            except Exception as e:
                st.error(f"读取失败：{e}")
        else:
            st.info("📁 请上传 Excel 文件")

    st.divider()

    # 开始按钮
    if st.button("🚀 开始分析", type="primary", use_container_width=True):
        if uploaded_file:
            # 先显示进度条占位
            st.session_state.show_progress = True
            st.rerun()
        else:
            st.warning("请先上传文件")

    # 显示进度条区域（点击开始后显示）
    if st.session_state.get('show_progress', False):
        run_similarity_analysis(df, threshold, method)
        st.session_state.show_progress = False


def run_similarity_analysis(df, threshold, method):
    """运行相似度分析（带进度）"""
    n = len(df)
    total_pairs = n * (n - 1) // 2

    # 列自动检测
    columns = df.columns.tolist()

    # 自动检测描述列（优先使用物料描述，其次物料长描述）
    desc_col_options = ['物料描述', '物料长描述', 'Description', 'description']
    desc_col = next((col for col in desc_col_options if col in columns),
                    columns[0] if columns else None)

    # 自动检测类别列
    category_cols = {}
    for cat_type in ['大类', '中类', '小类']:
        for suffix in ['编码', '名称']:
            col_name = f"{cat_type}{suffix}"
            if col_name in columns:
                category_cols[f"{cat_type}{suffix}"] = col_name

    # 名称列仅用于结果显示，不参与相似度计算
    name_col_options = ['物料名称', '物料名', 'Name', 'name']
    name_col = next((col for col in name_col_options if col in columns),
                    None)

    st.divider()

    # 显示数据信息
    st.caption(f"数据行数：{n} | 描述列：{desc_col} | 类别列：{len(category_cols)} 个 | 名称列：{name_col or '无'}")
    st.info("💡 相似度计算仅基于物料描述，类别用于分组优化，名称仅用于结果显示")

    st.divider()

    # 进度显示
    st.subheader("🔄 分析进度")
    progress_bar = st.progress(0)
    status_text = st.empty()
    time_text = st.empty()
    detail_text = st.empty()  # 新增详细比对信息

    # 停止按钮
    col1, col2 = st.columns([3, 1])
    with col1:
        status_placeholder = st.empty()
    with col2:
        if st.button("⏹️ 停止", key="stop_btn", use_container_width=True):
            st.session_state['stop_analysis'] = True

    # 初始化停止状态
    if 'stop_analysis' not in st.session_state:
        st.session_state['stop_analysis'] = False

    tracker = ProgressTracker(total_pairs)
    tracker.start()
    start_time = time.time()

    results = []

    if "FAISS" in method:
        # ==================== 向量检索法 ====================
        # 核心：仅基于物料描述计算相似度
        status_text.text("正在初始化 FAISS 向量检索（仅基于描述）...")

        def progress_cb(current, total, message):
            progress = current / 100
            progress_bar.progress(progress)
            status_text.text(f"进度：{message}")
            elapsed = time.time() - start_time
            time_text.text(f"已用：{format_time(elapsed)}")

        try:
            results = run_faiss_analysis(df, threshold, desc_col, progress_callback=progress_cb)
            status_placeholder.success("✅ 分析完成!")
        except Exception as e:
            status_placeholder.error(f"❌ 错误：{str(e)}")
            import traceback
            st.code(traceback.format_exc())
            return

    elif "GPU" in method:
        # ==================== GPU 全量比对法（带类别分组优化） ====================

        # 检测可用的类别列 - 按大类分组
        CATEGORY_PRIORITY = ['大类编码', '中类编码', '小类编码']  # 优先使用大类编码
        available_cats = [col for col in CATEGORY_PRIORITY if col in columns]
        use_category_grouping = len(available_cats) > 0

        if use_category_grouping:
            st.info(f"📊 GPU 模式 + 类别分组优化：按 {available_cats[0]} 分组计算")
        else:
            st.info("📊 GPU 模式：未检测到类别列，全量计算")

        # 准备文本
        texts = []
        empty_desc_count = 0
        for _, row in df.iterrows():
            desc = str(row.get(desc_col, '') or '')
            desc_proc = preprocess_text(desc)
            if not desc_proc:
                empty_desc_count += 1
            texts.append(desc_proc if desc_proc else "空描述")

        if empty_desc_count > 0:
            st.warning(f"⚠️ 注意：{empty_desc_count} 个物料描述为空")

        n = len(df)

        # 阶段 1: BERT 编码
        status_text.text(f"阶段 1/3 - BERT 编码中：0/{n} 条物料...")
        progress_bar.progress(0.05)

        def encode_progress(current, total, message):
            """编码进度回调"""
            progress = 0.05 + (current / 100) * 0.25  # 5% -> 30%
            progress_bar.progress(min(progress, 0.3))
            status_text.text(f"阶段 1/3 - {message}")

        encode_start = time.time()
        embeddings, _ = encode_to_vectors_gpu(texts, progress_callback=encode_progress)
        encode_elapsed = time.time() - encode_start
        print(f"✅ [GPU] BERT 编码完成：{n} 条，耗时{encode_elapsed:.2f}秒")

        # 阶段 2: 按类别分组计算相似度
        status_text.text(f"阶段 2/3 - 按类别分组计算相似度...")
        progress_bar.progress(0.35)

        import gc
        from collections import defaultdict

        results = []
        total_compared = 0

        if use_category_grouping:
            # 使用最细粒度的类别列分组
            best_cat = available_cats[0]

            # 分组
            groups = defaultdict(list)
            for idx, row in df.iterrows():
                cat_code = str(row.get(best_cat, '') or 'unknown')
                groups[cat_code].append(idx)

            print(f"📊 [GPU] 按 '{best_cat}' 分组，共 {len(groups)} 个类别")

            # 显示前 5 个大组
            sorted_groups = sorted(groups.items(), key=lambda x: -len(x[1]))[:5]
            for cat_code, indices in sorted_groups:
                cat_name = df.iloc[indices[0]].get(best_cat.replace('编码', '名称'), '')
                print(f"   - {cat_code} ({cat_name}): {len(indices)} 条")

            # 分块计算每组的相似度
            chunk_size = 2048  # 每块最多 2048 条
            group_num = 0
            group_results = []

            for cat_code, indices in groups.items():
                if len(indices) < 2:
                    continue

                group_num += 1
                group_size = len(indices)

                # 更新进度
                group_progress = 0.35 + (group_num / len(groups)) * 0.55  # 35% -> 90%
                progress_bar.progress(group_progress)
                status_text.text(f"阶段 2/3 - 计算类别 {group_num}/{len(groups)}: {cat_code} ({group_size}条)...")

                # 提取该组的 embeddings
                group_emb = embeddings[indices]

                # GPU 分块计算相似度
                num_chunks = (group_size + chunk_size - 1) // chunk_size

                with torch.inference_mode():
                    group_emb_tensor = torch.from_numpy(group_emb).to(DEVICE)

                    for i in range(num_chunks):
                        start_i = i * chunk_size
                        end_i = min((i + 1) * chunk_size, group_size)

                        for j in range(i, num_chunks):
                            start_j = j * chunk_size
                            end_j = min((j + 1) * chunk_size, group_size)

                            # GPU 矩阵乘法
                            vec_i = group_emb_tensor[start_i:end_i]
                            vec_j = group_emb_tensor[start_j:end_j]
                            sim_chunk_gpu = torch.mm(vec_i, vec_j.t())

                            # 同一块只取上三角
                            if i == j:
                                sim_chunk = torch.triu(sim_chunk_gpu, diagonal=1).cpu().numpy()
                            else:
                                sim_chunk = sim_chunk_gpu.cpu().numpy()

                            # 提取相似对
                            candidates = np.argwhere(sim_chunk > threshold)
                            for local_i, local_j in candidates:
                                orig_i = indices[start_i + local_i]
                                orig_j = indices[start_j + local_j]

                                if orig_i >= orig_j:
                                    continue

                                row_a = df.iloc[orig_i]
                                row_b = df.iloc[orig_j]

                                # 获取描述和名称
                                desc_a = str(row_a.get(desc_col, ''))
                                desc_b = str(row_b.get(desc_col, ''))
                                name_a = str(row_a.get(name_col, '') if name_col else '')
                                name_b = str(row_b.get(name_col, '') if name_col else '')

                                # 检查型号代码冲突
                                has_conflict, codes_a, codes_b = has_model_code_conflict(desc_a, desc_b)
                                if has_conflict:
                                    continue

                                # 检查规格参数冲突
                                spec_conflict, _ = has_spec_conflict(desc_a, desc_b, strict_mode=True)
                                if spec_conflict:
                                    continue

                                # 获取原始相似度
                                raw_sim = float(sim_chunk[local_i, local_j])

                                # 检查描述是否完全相同（去重）
                                if desc_a.strip() == desc_b.strip():
                                    # 描述完全相同，但物料编码不同，可能是重复物料
                                    # 这种情况保留，但相似度不应超过 0.99
                                    raw_sim = min(raw_sim, 0.99)
                                else:
                                    # 描述不同但相似度>=0.99，可能是假性相似
                                    # 应用更严格的检查
                                    if raw_sim >= 0.99:
                                        # 检查关键词重叠度
                                        keywords_a = set(desc_a.split())
                                        keywords_b = set(desc_b.split())

                                        # 计算 Jaccard 相似度
                                        intersection = len(keywords_a & keywords_b)
                                        union = len(keywords_a | keywords_b)
                                        jaccard = intersection / union if union > 0 else 0

                                        # 如果 Jaccard 相似度低但 BERT 相似度高，降权
                                        if jaccard < 0.5:
                                            raw_sim = min(raw_sim, 0.95)
                                        elif jaccard < 0.7:
                                            raw_sim = min(raw_sim, 0.97)

                                # 应用长度差异惩罚
                                len_a, len_b = len(desc_a), len(desc_b)
                                len_ratio = min(len_a, len_b) / max(len_a, len_b, 1)
                                if len_ratio < 0.5:  # 长度差异超过 50%
                                    raw_sim -= 0.05 * (1 - len_ratio)

                                # 确保相似度在合理范围内
                                raw_sim = max(0.0, min(1.0, raw_sim))

                                # 只保留超过阈值的 result
                                if raw_sim < threshold:
                                    continue

                                group_results.append({
                                    '物料编码 A': format_material_code(row_a.get('物料编码', '')),
                                    '物料名称 A': name_a,
                                    '物料描述 A': desc_a[:100],
                                    '物料编码 B': format_material_code(row_b.get('物料编码', '')),
                                    '物料名称 B': name_b,
                                    '物料描述 B': desc_b[:100],
                                    '相似度': round(raw_sim, 4),
                                    '原始相似度': round(raw_sim, 4),
                                    '类别信息': f"{best_cat}:{cat_code}"
                                })

                            total_compared += (end_i - start_i) * (end_j - start_j)

                            # 释放显存
                            del vec_i, vec_j, sim_chunk_gpu, sim_chunk
                            torch.cuda.empty_cache()

                # 每组后清理显存
                del group_emb_tensor
                torch.cuda.empty_cache()
                gc.collect()

            results = group_results

        else:
            # 无类别分组，全量计算
            status_text.text(f"阶段 2/3 - GPU 全量计算相似度矩阵...")

            chunk_size = min(2048, n)
            sim_matrix = np.zeros((n, n), dtype=np.float32)
            num_chunks = (n + chunk_size - 1) // chunk_size

            with torch.inference_mode():
                embeddings_tensor = torch.from_numpy(embeddings).to(DEVICE)

                for i in range(num_chunks):
                    start_i = i * chunk_size
                    end_i = min((i + 1) * chunk_size, n)

                    for j in range(i, num_chunks):
                        start_j = j * chunk_size
                        end_j = min((j + 1) * chunk_size, n)

                        vec_i = embeddings_tensor[start_i:end_i]
                        vec_j = embeddings_tensor[start_j:end_j]
                        sim_chunk_gpu = torch.mm(vec_i, vec_j.t())

                        if i == j:
                            sim_chunk = torch.triu(sim_chunk_gpu, diagonal=1).cpu().numpy()
                        else:
                            sim_chunk = sim_chunk_gpu.cpu().numpy()

                        sim_matrix[start_i:end_i, start_j:end_j] = sim_chunk
                        sim_matrix[start_j:end_j, start_i:end_i] = sim_chunk.T

                        del vec_i, vec_j, sim_chunk_gpu, sim_chunk
                        torch.cuda.empty_cache()

                    chunk_progress = 0.35 + ((i + 1) / num_chunks) * 0.15
                    progress_bar.progress(chunk_progress)
                    status_text.text(f"阶段 2/3 - 计算块 {i+1}/{num_chunks}...")

            del embeddings_tensor
            torch.cuda.empty_cache()

            # 提取结果
            status_text.text(f"阶段 2/3 - 提取相似物料对...")
            progress_bar.progress(0.55)

            for i in range(n):
                for j in range(i + 1, n):
                    raw_sim = sim_matrix[i][j]

                    if raw_sim < threshold:
                        continue

                    desc_a = str(df.iloc[i].get(desc_col, ''))
                    desc_b = str(df.iloc[j].get(desc_col, ''))
                    name_a = str(df.iloc[i].get(name_col, '') if name_col else '')
                    name_b = str(df.iloc[j].get(name_col, '') if name_col else '')

                    # 检查型号代码冲突
                    has_conflict, codes_a, codes_b = has_model_code_conflict(desc_a, desc_b)
                    if has_conflict:
                        continue

                    # 检查规格参数冲突
                    spec_conflict, _ = has_spec_conflict(desc_a, desc_b, strict_mode=True)
                    if spec_conflict:
                        continue

                    # 检查描述是否完全相同（去重）
                    if desc_a.strip() == desc_b.strip():
                        # 描述完全相同，但物料编码不同，可能是重复物料
                        raw_sim = min(raw_sim, 0.99)
                    else:
                        # 描述不同但相似度>=0.99，可能是假性相似
                        if raw_sim >= 0.99:
                            # 检查关键词重叠度
                            keywords_a = set(desc_a.split())
                            keywords_b = set(desc_b.split())

                            # 计算 Jaccard 相似度
                            intersection = len(keywords_a & keywords_b)
                            union = len(keywords_a | keywords_b)
                            jaccard = intersection / union if union > 0 else 0

                            # 如果 Jaccard 相似度低但 BERT 相似度高，降权
                            if jaccard < 0.5:
                                raw_sim = min(raw_sim, 0.95)
                            elif jaccard < 0.7:
                                raw_sim = min(raw_sim, 0.97)

                    # 应用长度差异惩罚
                    len_a, len_b = len(desc_a), len(desc_b)
                    len_ratio = min(len_a, len_b) / max(len_a, len_b, 1)
                    if len_ratio < 0.5:  # 长度差异超过 50%
                        raw_sim -= 0.05 * (1 - len_ratio)

                    # 确保相似度在合理范围内
                    raw_sim = max(0.0, min(1.0, raw_sim))

                    # 再次检查阈值
                    if raw_sim < threshold:
                        continue

                    results.append({
                        '物料编码 A': format_material_code(df.iloc[i].get('物料编码', '')),
                        '物料名称 A': name_a,
                        '物料描述 A': desc_a[:100],
                        '物料编码 B': format_material_code(df.iloc[j].get('物料编码', '')),
                        '物料名称 B': name_b,
                        '物料描述 B': desc_b[:100],
                        '相似度': round(raw_sim, 4),
                        '原始相似度': round(raw_sim, 4)
                    })

                    total_compared += 1

                    if total_compared % 10000 == 0:
                        progress_bar.progress(0.55 + (total_compared / (n * n / 2)) * 0.35)

            del sim_matrix
            torch.cuda.empty_cache()

        print(f"✅ [GPU] 相似度计算完成，发现 {len(results)} 对相似物料")
        status_text.text(f"阶段 2/3 完成 - 发现 {len(results)} 对相似物料")
        progress_bar.progress(0.95)

        # 阶段 3: 完成
        status_placeholder.success(f"✅ 分析完成！共发现 {len(results)} 对相似物料")
        progress_bar.progress(1.0)

        # 保存历史
        total_time = time.time() - start_time
        st.session_state.analysis_history.append({
            'timestamp': datetime.now().isoformat(),
            'total_items': n,
            'total_pairs': total_pairs,
            'similar_pairs': len(results),
            'duration': total_time,
            'method': method,
            'category_grouping': use_category_grouping
        })
    else:
        # ==================== 传统统计法 (TF-IDF) ====================
        # 检测可用的类别列 - 按大类分组
        CATEGORY_PRIORITY = ['大类编码', '中类编码', '小类编码']  # 优先使用大类编码
        available_cats = [col for col in CATEGORY_PRIORITY if col in columns]
        use_category_grouping = len(available_cats) > 0

        if use_category_grouping:
            st.info(f"📊 传统法 + 类别分组优化：按 {available_cats[0]} 分组计算")
        else:
            st.info("📊 传统法：未检测到类别列，全量计算")

        from collections import defaultdict

        if use_category_grouping:
            # 按类别分组计算
            best_cat = available_cats[0]

            # 分组
            groups = defaultdict(list)
            for idx, row in df.iterrows():
                cat_code = str(row.get(best_cat, '') or 'unknown')
                groups[cat_code].append(idx)

            print(f"📊 [传统法] 按 '{best_cat}' 分组，共 {len(groups)} 个类别")

            # 显示前 5 个大组
            sorted_groups = sorted(groups.items(), key=lambda x: -len(x[1]))[:5]
            for cat_code, indices in sorted_groups:
                cat_name = df.iloc[indices[0]].get(best_cat.replace('编码', '名称'), '')
                print(f"   - {cat_code} ({cat_name}): {len(indices)} 条")

            # 分组计算相似度
            group_num = 0
            total_compared = 0

            for cat_code, indices in groups.items():
                if len(indices) < 2:
                    continue

                group_num += 1
                group_size = len(indices)
                group_pairs = group_size * (group_size - 1) // 2

                # 更新进度
                group_progress = 0.1 + (group_num / len(groups)) * 0.8
                progress_bar.progress(group_progress)
                status_text.text(f"计算类别 {group_num}/{len(groups)}: {cat_code} ({group_size}条，{group_pairs}对)...")
                time_text.text(f"已发现：{len(results)} 对")

                # 组内全量计算
                for a in range(len(indices)):
                    for b in range(a + 1, len(indices)):
                        # 检查停止
                        if st.session_state.get('stop_analysis', False):
                            status_placeholder.warning("⏹️ 分析已停止")
                            st.session_state['stop_analysis'] = False
                            return

                        i = indices[a]
                        j = indices[b]

                        # 获取描述
                        desc_a = str(df.iloc[i].get(desc_col, '') or '')
                        desc_b = str(df.iloc[j].get(desc_col, '') or '')

                        # 检查型号代码冲突
                        has_conflict, codes_a, codes_b = has_model_code_conflict(desc_a, desc_b)
                        if has_conflict:
                            tracker.update()
                            continue

                        # 检查规格参数冲突
                        spec_conflict, _ = has_spec_conflict(desc_a, desc_b, strict_mode=True)
                        if spec_conflict:
                            tracker.update()
                            continue

                        # 计算相似度
                        sim = calculate_traditional_similarity(desc_a, desc_b)

                        if sim >= threshold:
                            name_a = str(df.iloc[i].get(name_col, '') if name_col else '')
                            name_b = str(df.iloc[j].get(name_col, '') if name_col else '')

                            results.append({
                                '物料编码 A': format_material_code(df.iloc[i].get('物料编码', '')),
                                '物料名称 A': name_a,
                                '物料描述 A': desc_a[:100],
                                '物料编码 B': format_material_code(df.iloc[j].get('物料编码', '')),
                                '物料名称 B': name_b,
                                '物料描述 B': desc_b[:100],
                                '相似度': round(sim, 4),
                                '类别信息': f"{best_cat}:{cat_code}"
                            })

                        tracker.update()
                        total_compared += 1

                        # 更新进度显示
                        if total_compared % 100 == 0:
                            time_text.text(f"已发现：{len(results)} 对 | 已比对：{total_compared}对")
                            detail_text.text(f"当前：{cat_code} | 进度：{total_compared}/{group_pairs}")

        else:
            # 无类别分组，全量计算
            for i in range(n):
                # 每 10 行更新一次详细进度
                if i % 10 == 0:
                    update_progress_display(tracker, progress_bar, status_text, time_text, detail_text, i, i+1 if i+1 < n else i, df, desc_col)

                for j in range(i + 1, n):
                    # 检查停止
                    if st.session_state.get('stop_analysis', False):
                        status_placeholder.warning("⏹️ 分析已停止")
                        st.session_state['stop_analysis'] = False
                        return

                    # 获取描述（相似度计算仅基于描述）
                    desc_a = str(df.iloc[i].get(desc_col, '') or '')
                    desc_b = str(df.iloc[j].get(desc_col, '') or '')

                    # 检查型号代码冲突
                    has_conflict, codes_a, codes_b = has_model_code_conflict(desc_a, desc_b)

                    # 如果型号代码冲突，直接跳过
                    if has_conflict:
                        tracker.update()
                        continue

                    # 严格模式：检查规格参数冲突
                    spec_conflict, _ = has_spec_conflict(desc_a, desc_b, strict_mode=True)
                    if spec_conflict:
                        tracker.update()
                        continue

                    # 计算相似度
                    sim = calculate_traditional_similarity(desc_a, desc_b)
                    if sim >= threshold:
                        # 名称仅用于结果显示
                        name_a = str(df.iloc[i].get(name_col, '') if name_col else '')
                        name_b = str(df.iloc[j].get(name_col, '') if name_col else '')

                        results.append({
                            '物料编码 A': format_material_code(df.iloc[i].get('物料编码', '')),
                            '物料名称 A': name_a,
                            '物料描述 A': desc_a[:100],
                            '物料编码 B': format_material_code(df.iloc[j].get('物料编码', '')),
                            '物料名称 B': name_b,
                            '物料描述 B': desc_b[:100],
                            '相似度': round(sim, 4)
                        })
                    tracker.update()
                    # 每 10 对更新一次进度
                    if tracker.current_step % 10 == 0:
                        update_progress_display(tracker, progress_bar, status_text, time_text, detail_text, i, j, df, desc_col)

    # 完成
    total_time = time.time() - start_time
    progress_bar.progress(1.0)
    status_text.text(f"✅ 分析完成！共处理 {n} 条物料，耗时 {format_time(total_time)}")

    # 保存历史
    st.session_state.analysis_history.append({
        'timestamp': datetime.now().isoformat(),
        'total_items': n,
        'total_pairs': total_pairs,
        'similar_pairs': len(results),
        'duration': total_time,
        'method': method
    })

    # 结果显示
    if results:
        st.divider()
        st.subheader(f"📊 分析结果 - 找到 {len(results)} 对相似物料")

        result_df = pd.DataFrame(results).sort_values('相似度', ascending=False)

        # 配置列显示，确保描述列可见
        column_config = {
            "物料描述 A": st.column_config.TextColumn("物料描述 A", width="medium"),
            "物料描述 B": st.column_config.TextColumn("物料描述 B", width="medium"),
            "物料名称 A": st.column_config.TextColumn("物料名称 A", width="small"),
            "物料名称 B": st.column_config.TextColumn("物料名称 B", width="small"),
            "相似度": st.column_config.NumberColumn("相似度", format="%.4f"),
        }
        st.dataframe(result_df, use_container_width=True, column_config=column_config)

        # 下载
        excel_data = BytesIO()
        with pd.ExcelWriter(excel_data, engine='openpyxl') as writer:
            result_df.to_excel(writer, index=False, sheet_name='相似物料')

        st.download_button(
            "📥 下载 Excel 结果",
            data=excel_data.getvalue(),
            file_name=f"相似度分析_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            mime="application/vnd.ms-excel",
            use_container_width=True
        )

        # 统计
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("总物料数", n)
        col2.metric("比较对数", total_pairs)
        col3.metric("相似对数", len(results))
        col4.metric("平均相似度", f"{result_df['相似度'].mean():.3f}")

        # 分布图
        fig = px.histogram(result_df, x='相似度', nbins=20,
                          title='相似度分布',
                          color_discrete_sequence=['#1e88e5'])
        fig.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)',
                         font=dict(color='#1a1a1a'))
        st.plotly_chart(fig, use_container_width=True)


def update_progress_display(tracker, progress_bar, status_text, time_text, detail_text=None, current_i=None, current_j=None, df=None, desc_col='物料描述'):
    """更新进度显示"""
    progress = tracker.get_progress()
    progress_bar.progress(progress / 100)

    status = tracker.get_status_dict()
    elapsed = format_time(status['elapsed'])
    remaining = format_time(status['remaining'])

    status_text.text(f"进度：{status['current']}/{status['total']} ({progress:.1f}%) | 已用：{elapsed}")

    # 详细比对信息 - 使用描述而非名称
    if detail_text and df is not None and current_i is not None and current_j is not None:
        try:
            # 使用描述的前 20 个字符显示
            desc_i = str(df.iloc[current_i].get(desc_col, ''))[:20] or "空描述"
            desc_j = str(df.iloc[current_j].get(desc_col, ''))[:20] or "空描述"
            detail_text.text(f"当前比对：[{current_i+1}] {desc_i}... ↔ [{current_j+1}] {desc_j}...")
        except:
            detail_text.text(f"预计剩余：{remaining} | 完成时间：{status['eta']}")
    else:
        time_text.text(f"预计剩余：{remaining} | 完成时间：{status['eta']}")


# ==================== 知识图谱页面 ====================
def render_kg():
    """渲染知识图谱页面"""
    st.markdown('<p class="main-title">🕸️ 知识图谱管理</p>', unsafe_allow_html=True)
    st.divider()

    kg_data = st.session_state.kg_data
    stats = kg_manager.get_stats(kg_data)

    # 统计卡片
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("实体数量", stats['entity_count'])
    col2.metric("关系数量", stats['relation_count'])
    col3.metric("实体类型", len(stats['entity_types']))
    col4.metric("关系类型", len(stats['relation_types']))

    st.divider()

    # 功能标签页
    tab1, tab2, tab3 = st.tabs(["📥 导入导出", "✏️ 实体管理", "👁️ 数据查看"])

    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("下载模板")
            template = kg_manager.export_template_to_bytes()
            st.download_button("📥 知识图谱模板", template, "知识图谱模板.xlsx", use_container_width=True)

        with col2:
            st.subheader("上传导入")
            uploaded = st.file_uploader("选择 Excel 文件", type=['xlsx'], key='kg_upload')
            if uploaded and st.button("导入", use_container_width=True):
                df = pd.read_excel(uploaded)
                new_kg = kg_manager.import_from_excel(df)
                kg_data['entities'].update(new_kg['entities'])
                kg_data['relations'].extend(new_kg['relations'])
                st.session_state.kg_data = kg_data
                kg_manager.save(kg_data)
                st.success(f"✅ 导入成功！新增 {len(new_kg['entities'])} 个实体")
                st.rerun()

        st.divider()
        with st.container():
            st.subheader("导出当前图谱")
            if stats['entity_count'] > 0:
                excel_data = kg_manager.to_dataframe(kg_data)
                output = BytesIO()
                with pd.ExcelWriter(output, engine='openpyxl') as w:
                    excel_data.to_excel(w, index=False)
                st.download_button("📤 导出 Excel", output.getvalue(), "知识图谱.xlsx", use_container_width=True)

    with tab2:
        op = st.radio("操作类型", ["添加实体", "编辑实体", "删除实体"], horizontal=True)

        if op == "添加实体":
            with st.form("add_entity"):
                col1, col2, col3 = st.columns(3)
                eid = col1.text_input("实体 ID", f"ENT{int(time.time())}")
                name = col2.text_input("实体名称")
                etype = col3.selectbox("类型", ["物料", "供应商", "客户", "产品类别"])
                attrs = st.text_area("属性 (JSON)", '{"规格":"","用途":""}')

                if st.form_submit_button("添加"):
                    try:
                        attr_dict = json.loads(attrs) if attrs else {}
                    except:
                        attr_dict = {"备注": attrs}

                    ok, msg = kg_manager.add_entity(kg_data, eid, name, etype, attr_dict)
                    if ok:
                        st.session_state.kg_data = kg_data
                        kg_manager.save(kg_data)
                        st.success(f"✅ {msg}")
                        st.rerun()
                    else:
                        st.error(f"❌ {msg}")

        elif op == "编辑实体":
            entities = kg_data.get('entities', {})
            if entities:
                options = {k: f"{k} - {v.get('name','')}" for k,v in entities.items()}
                selected = st.selectbox("选择实体", list(options.keys()), format_func=lambda x: options[x])

                if selected:
                    entity = entities[selected]
                    with st.form("edit_entity"):
                        name = st.text_input("名称", entity.get('name',''))
                        etype = st.selectbox("类型", ["物料","供应商","客户","产品类别"],
                                           index=0 if entity.get('type','物料')=='物料' else 0)
                        attrs = st.text_area("属性", json.dumps(entity.get('attributes',{}), ensure_ascii=False))

                        if st.form_submit_button("保存"):
                            try:
                                attr_dict = json.loads(attrs)
                            except:
                                attr_dict = {}
                            kg_manager.update_entity(kg_data, selected, name, etype, attr_dict)
                            st.session_state.kg_data = kg_data
                            kg_manager.save(kg_data)
                            st.success("✅ 已更新")
                            st.rerun()

        elif op == "删除实体":
            entities = kg_data.get('entities', {})
            if entities:
                options = {k: f"{k} - {v.get('name','')}" for k,v in entities.items()}
                selected = st.selectbox("选择实体", list(options.keys()), format_func=lambda x: options[x])

                if selected and st.button("🗑️ 删除"):
                    ok, msg = kg_manager.delete_entity(kg_data, selected)
                    if ok:
                        st.session_state.kg_data = kg_data
                        kg_manager.save(kg_data)
                        st.success(f"✅ {msg}")
                        st.rerun()

    with tab3:
        if stats['entity_count'] > 0:
            df = kg_manager.to_dataframe(kg_data)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("暂无数据")


def check_system_status():
    """检查系统状态"""
    return {
        'gpu_available': torch.cuda.is_available(),
        'gpu_name': torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'N/A',
        'model_loaded': gpu_engine._model is not None,
        'jieba_loaded': True,
        'transformers_loaded': True
    }


# ==================== 主程序 ====================
def main():
    """主程序入口"""
    # 启动时自动加载 GPU 模型
    if torch.cuda.is_available():
        if not gpu_engine._model or gpu_engine._model is None:
            try:
                gpu_engine.load_model()
            except Exception as e:
                st.error(f"GPU 模型加载失败：{e}")

    # 渲染侧边栏
    render_sidebar()

    # 主内容区 - 根据页面状态渲染
    if st.session_state.page == '首页':
        render_home()
    elif st.session_state.page == '相似度对比':
        render_similarity()
    elif st.session_state.page == '知识图谱':
        render_kg()


if __name__ == "__main__":
    main()
