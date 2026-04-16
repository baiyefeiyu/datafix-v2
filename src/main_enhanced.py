"""
北元化工物料相似度对比平台 - GPU 增强版
功能：
- 实时进度显示 + GPU 负载监控 + 动态预计时间
- 知识图谱管理（Excel 导入/导出、页面增删改查）
"""
import streamlit as st
import pandas as pd
import numpy as np
import os
import torch
import time
from pathlib import Path
import json
from io import BytesIO
from datetime import datetime

# 导入 GPU 优化的相似度计算
from gpu_similarity import (
    calculate_gpu_similarity,
    calculate_batch_gpu_similarity,
    get_gpu_status,
    gpu_engine,
    calculate_traditional_similarity,
    DEVICE,
    preprocess_text
)

# 导入进度监控
from progress_monitor import ProgressTracker, get_gpu_load, format_time

# 导入知识图谱管理
from kg_manager import kg_manager

# 设置页面配置
st.set_page_config(
    page_title="北元化工物料相似度对比平台 (GPU 增强版)",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 创建数据目录
DATA_DIR = Path("./beiyuan-material-data")
os.makedirs(DATA_DIR, exist_ok=True)

# 初始化 session state
if 'kg_data' not in st.session_state:
    st.session_state.kg_data = kg_manager.load()
if 'similarity_results' not in st.session_state:
    st.session_state.similarity_results = None


# ==================== 状态检查函数 ====================
def check_system_status():
    """检查系统状态"""
    status = {
        'gpu_available': torch.cuda.is_available(),
        'gpu_name': torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'N/A',
        'gpu_memory': round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 1) if torch.cuda.is_available() else 0,
        'model_loaded': gpu_engine._model is not None,
        'model_name': gpu_engine.model_name,
        'jieba_loaded': False,
        'transformers_loaded': False,
    }

    try:
        import jieba
        status['jieba_loaded'] = True
    except ImportError:
        pass

    try:
        import transformers
        status['transformers_loaded'] = True
    except ImportError:
        pass

    return status


def render_status_badge(enabled: bool, feature_name: str):
    """渲染状态徽章"""
    if enabled:
        return f'<span style="background-color: #28a745; color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: bold;">✅ {feature_name} 已启用</span>'
    else:
        return f'<span style="background-color: #dc3545; color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: bold;">❌ {feature_name} 未启用</span>'


# ==================== 辅助函数 ====================
def to_excel(df, sheet_name='Sheet1'):
    """转换为 Excel"""
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)
    return output.getvalue()


def kg_to_excel(kg_data):
    """知识图谱转 Excel"""
    df = kg_manager.to_dataframe(kg_data)
    return to_excel(df, '知识图谱')


# ==================== 主界面 ====================
def main():
    # 检查系统状态
    status = check_system_status()

    # 标题区 - 显示状态徽章
    col_title, col_status = st.columns([3, 2])

    with col_title:
        st.title("🧪 北元化工物料相似度对比平台")
        st.caption("GPU 增强版 - 实时进度监控 + 知识图谱管理")

    with col_status:
        gpu_enabled = status['gpu_available'] and status['model_loaded']
        gpu_badge = render_status_badge(gpu_enabled, 'GPU 加速')
        model_badge = render_status_badge(status['transformers_loaded'] and status['jieba_loaded'], '中文预处理模型')
        st.markdown(f'{gpu_badge} &nbsp; {model_badge}', unsafe_allow_html=True)

    # 侧边栏
    with st.sidebar:
        st.header("📊 系统状态")

        # GPU 实时负载
        st.subheader("🎮 GPU 实时负载")
        gpu_info = get_gpu_load()

        if gpu_info.get('name') != 'N/A':
            # 显存使用进度条
            mem_usage = gpu_info.get('memory_used', 0)
            mem_total = gpu_info.get('memory_total', 1)
            mem_percent = (mem_usage / mem_total) * 100

            st.metric("GPU", gpu_info.get('name', 'Unknown'))
            st.metric("显存使用", f"{mem_usage:.2f} GB / {mem_total:.2f} GB")
            st.progress(mem_percent / 100)
            st.caption(f"显存使用率：{mem_percent:.1f}%")

            # 估算利用率
            utilization = gpu_info.get('utilization', 0)
            st.caption(f"估算利用率：{utilization:.1f}%")
        else:
            st.warning("GPU 不可用")

        st.divider()

        # 模型控制
        st.subheader("⚙️ 模型控制")
        if not status['model_loaded']:
            if st.button("🔥 预加载模型到 GPU", use_container_width=True, type="primary"):
                with st.spinner("正在加载模型到 GPU..."):
                    gpu_engine.load_model()
                st.success("✅ 模型已加载到 GPU!")
                st.rerun()
        else:
            st.success("✅ 模型已在 GPU 中")
            if st.button("🔄 重新加载模型", use_container_width=True):
                gpu_engine._model = None
                gpu_engine._tokenizer = None
                gpu_engine.load_model()
                st.rerun()

        if st.button("🧹 清理显存", use_container_width=True):
            torch.cuda.empty_cache()
            st.success("✅ 显存已清理!")

        st.divider()

        # 页面选择
        st.subheader("📑 页面导航")
        page = st.radio(
            "选择页面",
            ["物料相似度对比", "知识图谱管理"],
            label_visibility="collapsed"
        )

        st.divider()

        # 文件上传（仅在相似度页面显示）
        if page == "物料相似度对比":
            st.subheader("📁 上传文件")
            uploaded_file = st.file_uploader(
                "上传 Excel 文件",
                type=['xlsx', 'xls'],
                help="包含物料名称和描述的 Excel 文件"
            )

            st.divider()

            # 相似度设置
            st.subheader("🎯 相似度设置")
            threshold = st.slider("相似度阈值", 0.5, 0.95, 0.7, 0.01)

            if status['gpu_available'] and status['model_loaded']:
                method_options = ["GPU 加速 (BERT)", "传统方法 (TF-IDF)"]
            else:
                method_options = ["传统方法 (TF-IDF)"]

            method = st.radio(
                "计算方法",
                method_options,
                help="GPU 加速使用 BERT 模型，精度更高"
            )

            return uploaded_file, threshold, method, page
        else:
            return None, 0.7, "GPU", page

    # 主内容区
    if st.session_state.get('page', '物料相似度对比') == "物料相似度对比":
        render_similarity_page(status)
    else:
        render_kg_page()


# ==================== 相似度对比页面 ====================
def render_similarity_page(status):
    """渲染相似度对比页面"""
    uploaded_file = st.session_state.get('uploaded_file')
    threshold = st.session_state.get('threshold', 0.7)
    method = st.session_state.get('method', 'GPU')

    if uploaded_file:
        try:
            df = pd.read_excel(uploaded_file)
            st.success(f"✅ 成功加载 {len(df)} 条物料数据")

            with st.expander("📋 数据预览"):
                st.dataframe(df.head(10), use_container_width=True)

            columns = df.columns.tolist()
            name_col = st.selectbox(
                "物料名称列",
                columns,
                index=columns.index('物料名称') if '物料名称' in columns else 0
            )
            desc_col = st.selectbox(
                "物料描述列",
                columns,
                index=columns.index('物料长描述') if '物料长描述' in columns else 0
            )

            # 开始计算
            if st.button("🚀 开始计算相似度", type="primary", use_container_width=True):
                calculate_with_progress(df, name_col, desc_col, threshold, method)

        except Exception as e:
            st.error(f"❌ 错误：{e}")
    else:
        render_welcome()


def calculate_with_progress(df, name_col, desc_col, threshold, method):
    """带进度条的计算"""

    n = len(df)
    total_pairs = n * (n - 1) // 2

    # 创建进度追踪器
    tracker = ProgressTracker(total_pairs)
    tracker.start()

    # 进度显示容器
    progress_container = st.container()
    result_container = st.container()

    with progress_container:
        st.subheader("🔄 计算进度")

        # 进度条
        progress_bar = st.progress(0)
        status_text = st.empty()
        time_text = st.empty()
        gpu_text = st.empty()

        # 开始计算
        start_time = time.time()
        results = []

        if "GPU" in method:
            # GPU 批量编码（带进度）
            st.info("📊 正在编码文本...")

            # 准备文本
            texts = []
            for _, row in df.iterrows():
                desc = str(row.get(desc_col, '') or '')
                name = str(row.get(name_col, '') or '')
                desc_proc = preprocess_text(desc)
                name_proc = preprocess_text(name)
                text = f"{name_proc} {desc_proc}" if name_proc and desc_proc else (name_proc or desc_proc or "")
                texts.append(text)

            # 批量编码
            n_batches = (len(texts) + gpu_engine.batch_size - 1) // gpu_engine.batch_size
            all_embeddings = []

            for i in range(0, len(texts), gpu_engine.batch_size):
                batch_texts = texts[i:i + gpu_engine.batch_size]
                inputs = gpu_engine.tokenizer(
                    batch_texts,
                    padding=True,
                    truncation=True,
                    max_length=128,
                    return_tensors="pt"
                ).to(DEVICE)

                with torch.no_grad():
                    outputs = gpu_engine.model(**inputs)
                    cls_embeddings = outputs.last_hidden_state[:, 0, :]
                    all_embeddings.append(cls_embeddings.cpu().numpy())

                tracker.update(len(batch_texts))
                progress = tracker.get_progress()
                progress_bar.progress(progress / 100)

                # 更新状态
                status = tracker.get_status_dict()
                elapsed = format_time(status['elapsed'])
                remaining = format_time(status['remaining'])

                status_text.text(f"编码进度：{status['current']}/{status['total']} ({progress:.1f}%)")
                time_text.text(f"已用：{elapsed} | 预计剩余：{remaining} | 预计完成：{status['eta']}")

                # GPU 负载
                gpu_info = get_gpu_load()
                gpu_text.text(f"GPU 显存：{gpu_info['memory_used']:.2f} GB / {gpu_info['memory_total']:.2f} GB")

            embeddings = np.vstack(all_embeddings)

            # 计算相似度矩阵
            st.info("🔢 正在计算相似度矩阵...")
            from sklearn.metrics.pairwise import cosine_similarity
            sim_matrix = cosine_similarity(embeddings)

            progress_bar.progress(1.0)
            status_text.text("✅ 编码完成！正在提取结果...")

            # 提取结果
            results = []
            for i in range(n):
                for j in range(i + 1, n):
                    if sim_matrix[i][j] >= threshold:
                        results.append({
                            'index_a': i,
                            'index_b': j,
                            'name_a': df.iloc[i].get(name_col, ''),
                            'name_b': df.iloc[j].get(name_col, ''),
                            'desc_a': df.iloc[i].get(desc_col, ''),
                            'desc_b': df.iloc[j].get(desc_col, ''),
                            'similarity': sim_matrix[i][j]
                        })

        else:
            # 传统方法
            for i in range(n):
                for j in range(i + 1, n):
                    sim = calculate_traditional_similarity(
                        df.iloc[i].get(desc_col, ''),
                        df.iloc[j].get(desc_col, ''),
                        df.iloc[i].get(name_col, ''),
                        df.iloc[j].get(name_col, '')
                    )

                    tracker.update()
                    progress = tracker.get_progress()
                    progress_bar.progress(progress / 100)

                    if sim >= threshold:
                        results.append({
                            'index_a': i,
                            'index_b': j,
                            'name_a': df.iloc[i].get(name_col, ''),
                            'name_b': df.iloc[j].get(name_col, ''),
                            'desc_a': df.iloc[i].get(desc_col, ''),
                            'desc_b': df.iloc[j].get(desc_col, ''),
                            'similarity': sim
                        })

                    # 更新状态（每 10 次）
                    if tracker.current_step % 10 == 0:
                        status = tracker.get_status_dict()
                        elapsed = format_time(status['elapsed'])
                        remaining = format_time(status['remaining'])
                        status_text.text(f"计算进度：{status['current']}/{status['total']} ({progress:.1f}%)")
                        time_text.text(f"已用：{elapsed} | 预计剩余：{remaining}")

        # 完成
        total_time = time.time() - start_time
        progress_bar.progress(1.0)
        status_text.text(f"✅ 计算完成！共耗时 {format_time(total_time)}")
        time_text.text("")
        gpu_text.text("")

        # 显示结果
        with result_container:
            if results:
                st.success(f"✅ 找到 {len(results)} 对相似物料 (总耗时：{format_time(total_time)}秒)")

                result_df = pd.DataFrame(results)
                result_df['similarity'] = result_df['similarity'].round(4)
                result_df = result_df.sort_values('similarity', ascending=False)

                st.subheader(f"📊 相似物料列表 (阈值 ≥ {threshold})")
                st.dataframe(result_df, use_container_width=True)

                # 下载
                excel_data = to_excel(result_df, '相似物料对比结果')
                st.download_button(
                    "📥 下载 Excel 结果",
                    data=excel_data,
                    file_name=f"相似物料对比结果_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                    mime="application/vnd.ms-excel",
                    use_container_width=True
                )

                # 统计
                st.subheader("📈 统计信息")
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("总物料数", n)
                col2.metric("比较对数", total_pairs)
                col3.metric("相似对数", len(results))
                col4.metric("平均相似度", f"{result_df['similarity'].mean():.3f}")

                st.subheader("📊 相似度分布")
                st.bar_chart(result_df['similarity'].value_counts().sort_index())

            else:
                st.warning(f"⚠️ 未找到相似度 ≥ {threshold} 的物料对")

    # 保存 session state
    st.session_state.similarity_results = results if results else None


def render_welcome():
    """渲染欢迎界面"""
    st.markdown("""
    ### 📖 使用说明

    1. **上传文件**: 在左侧边栏上传包含物料信息的 Excel 文件
    2. **选择列**: 指定物料名称和描述所在的列
    3. **设置阈值**: 调整相似度阈值 (0.5-0.95)
    4. **开始计算**: 点击计算按钮，实时查看进度和 GPU 负载
    5. **查看结果**: 查看并下载相似物料对比结果

    ---

    ### ⚡ GPU 加速优势

    | 特性 | CPU | GPU (RTX 3060) |
    |------|-----|----------------|
    | 单次计算 | ~150ms | ~5ms |
    | 100 条物料 | ~45 秒 | ~4.5 秒 |
    | 1000 条物料 | ~45 分钟 | ~4.5 分钟 |

    ---

    ### 📋 文件格式要求

    | 列名 | 说明 | 必填 |
    |------|------|------|
    | 物料名称 | 物料的名称 | ✅ |
    | 物料长描述 | 物料的详细描述 | ✅ |
    | 物料编码 | 物料的唯一编码 | ❌ |

    """)


# ==================== 知识图谱页面 ====================
def render_kg_page():
    """渲染知识图谱管理页面"""
    st.title("🕸️ 知识图谱管理")

    # 加载知识图谱
    kg_data = st.session_state.kg_data
    stats = kg_manager.get_stats(kg_data)

    # 统计卡片
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("实体数量", stats['entity_count'])
    col2.metric("关系数量", stats['relation_count'])
    col3.metric("实体类型数", len(stats['entity_types']))
    col4.metric("关系类型数", len(stats['relation_types']))

    st.divider()

    # 功能选项卡
    tab1, tab2, tab3, tab4 = st.tabs(["📥 导入 Excel", "📤 导出 Excel", "✏️ 编辑实体", "👁️ 查看图谱"])

    with tab1:
        st.subheader("从 Excel 导入知识图谱")
        st.info("💡 请先下载模板，填写后再上传")

        # 下载模板
        template_data = kg_manager.export_template_to_bytes()
        st.download_button(
            label="📥 下载知识图谱模板",
            data=template_data,
            file_name="知识图谱模板.xlsx",
            mime="application/vnd.ms-excel",
            use_container_width=True
        )

        st.divider()

        # 上传文件
        uploaded_kg = st.file_uploader("上传填写好的 Excel 文件", type=['xlsx', 'xls'])

        if uploaded_kg:
            if st.button("📥 导入知识图谱", type="primary"):
                try:
                    df = pd.read_excel(uploaded_kg)
                    new_kg = kg_manager.import_from_excel(df)

                    # 合并知识图谱
                    kg_data['entities'].update(new_kg['entities'])
                    kg_data['relations'].extend(new_kg['relations'])

                    st.session_state.kg_data = kg_data
                    kg_manager.save(kg_data)

                    new_entities = len(new_kg['entities'])
                    new_relations = len(new_kg['relations'])

                    st.success(f"✅ 导入成功！新增 {new_entities} 个实体，{new_relations} 个关系")
                    st.rerun()

                except Exception as e:
                    st.error(f"❌ 导入失败：{e}")

    with tab2:
        st.subheader("导出知识图谱到 Excel")

        if stats['entity_count'] > 0:
            if st.button("📤 导出当前知识图谱", type="primary"):
                excel_data = kg_to_excel(kg_data)
                st.download_button(
                    label="📥 下载 Excel 文件",
                    data=excel_data,
                    file_name=f"知识图谱_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                    mime="application/vnd.ms-excel",
                    use_container_width=True
                )
        else:
            st.warning("知识图谱为空，请先添加实体")

    with tab3:
        st.subheader("实体管理")

        # 操作类型
        op = st.radio("选择操作", ["添加实体", "编辑实体", "删除实体"], horizontal=True)

        if op == "添加实体":
            with st.form("add_entity_form"):
                col1, col2, col3 = st.columns(3)
                entity_id = col1.text_input("实体 ID", value=f"ENT{datetime.now().strftime('%Y%m%d%H%M%S')}")
                name = col2.text_input("实体名称")
                entity_type = col3.selectbox("实体类型", ["物料", "供应商", "客户", "产品类别"])

                attributes_str = st.text_area("属性 (JSON 格式)", value='{"规格": "", "用途": ""}')

                submitted = st.form_submit_button("添加", type="primary")

                if submitted:
                    if not entity_id or not name:
                        st.error("实体 ID 和名称不能为空")
                    else:
                        try:
                            attributes = json.loads(attributes_str) if attributes_str else {}
                        except:
                            attributes = {"备注": attributes_str}

                        success, msg = kg_manager.add_entity(kg_data, entity_id, name, entity_type, attributes)
                        if success:
                            st.session_state.kg_data = kg_data
                            kg_manager.save(kg_data)
                            st.success(f"✅ {msg}")
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")

        elif op == "编辑实体":
            # 选择要编辑的实体
            entity_options = {k: f"{k} - {v.get('name', '')}" for k, v in kg_data.get('entities', {}).items()}
            selected_id = st.selectbox("选择实体", list(entity_options.keys()), format_func=lambda x: entity_options[x])

            if selected_id:
                entity = kg_data['entities'].get(selected_id, {})
                with st.form("edit_entity_form"):
                    col1, col2, col3 = st.columns(3)
                    entity_id = col1.text_input("实体 ID", value=selected_id, disabled=True)
                    name = col2.text_input("实体名称", value=entity.get('name', ''))
                    entity_type = col3.selectbox("实体类型", ["物料", "供应商", "客户", "产品类别"], index=0 if entity.get('type', '物料') == '物料' else 0)

                    attributes_str = st.text_area("属性 (JSON 格式)", value=json.dumps(entity.get('attributes', {}), ensure_ascii=False))

                    submitted = st.form_submit_button("保存修改", type="primary")

                    if submitted:
                        try:
                            attributes = json.loads(attributes_str) if attributes_str else {}
                        except:
                            attributes = {"备注": attributes_str}

                        success, msg = kg_manager.update_entity(kg_data, selected_id, name, entity_type, attributes)
                        if success:
                            st.session_state.kg_data = kg_data
                            kg_manager.save(kg_data)
                            st.success(f"✅ {msg}")
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")

        elif op == "删除实体":
            entity_options = {k: f"{k} - {v.get('name', '')}" for k, v in kg_data.get('entities', {}).items()}
            selected_id = st.selectbox("选择要删除的实体", list(entity_options.keys()), format_func=lambda x: entity_options[x])

            if selected_id and st.button("🗑️ 删除实体", type="primary"):
                success, msg = kg_manager.delete_entity(kg_data, selected_id)
                if success:
                    st.session_state.kg_data = kg_data
                    kg_manager.save(kg_data)
                    st.success(f"✅ {msg}")
                    st.rerun()
                else:
                    st.error(f"❌ {msg}")

    with tab4:
        st.subheader("知识图谱数据")

        if stats['entity_count'] > 0:
            # 显示为表格
            df = kg_manager.to_dataframe(kg_data)
            st.dataframe(df, use_container_width=True)

            # 实体类型分布
            st.subheader("实体类型分布")
            type_dist = pd.DataFrame(list(stats['entity_types'].items()), columns=['类型', '数量'])
            st.bar_chart(type_dist.set_index('类型'))

            # 关系类型分布
            st.subheader("关系类型分布")
            rel_dist = pd.DataFrame(list(stats['relation_types'].items()), columns=['类型', '数量'])
            st.bar_chart(rel_dist.set_index('类型'))
        else:
            st.info("📭 知识图谱为空，请先导入或添加实体")


# ==================== 入口 ====================
if __name__ == "__main__":
    # 初始化页面
    if 'page' not in st.session_state:
        st.session_state.page = '物料相似度对比'

    result = main()

    if result:
        uploaded_file, threshold, method, page = result
        st.session_state.uploaded_file = uploaded_file
        st.session_state.threshold = threshold
        st.session_state.method = method
        st.session_state.page = page
