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

# 设置页面配置
st.set_page_config(
    page_title="北元化工物料相似度对比平台",
    page_icon="🧪",
    layout="wide"
)

# 创建数据目录
DATA_DIR = Path("./beiyuan-material-data")
os.makedirs(DATA_DIR, exist_ok=True)

# 尝试导入中文预训练模型相关库（可选功能）
try:
    from transformers import AutoTokenizer, AutoModel
    import torch
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    st.warning("⚠️ transformers 库未安装，将使用传统方法计算相似度。如需更高精度，请运行：pip install transformers torch")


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
    # 只处理数字 + 点号 + 单位的模式，且点号前后都是非数字字符
    text = re.sub(r'(\d)\.+(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)

    # 处理连续的多个点号（非小数点）, 如 "72...mm" -> "72mm"
    text = re.sub(r'(\d)\.{2,}(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)

    # 使用 jieba 进行中文分词
    words = jieba.lcut(text)

    # 去除常见的标点符号和无意义词
    stopwords = {'的', '和', '与', '及', '在', '是', '有', '为', '中', '等', '之', '上', '下', '内', '外',
                 ' ', '', '-', '_', '—', '－', ' '}
    filtered_words = [word.strip() for word in words if word.strip() not in stopwords]

    return ' '.join(filtered_words)


def calculate_traditional_similarity(desc_a, desc_b, name_a, name_b):
    """传统的相似度计算方法"""
    # 文本预处理
    desc_a_proc = preprocess_text(desc_a)
    desc_b_proc = preprocess_text(desc_b)
    name_a_proc = preprocess_text(name_a)
    name_b_proc = preprocess_text(name_b)

    # 长描述相似度（权重 80%）
    desc_sim = 0.0
    if desc_a_proc and desc_b_proc:
        # TF-IDF + 余弦相似度
        tfidf = TfidfVectorizer()
        try:
            tfidf_matrix = tfidf.fit_transform([desc_a_proc, desc_b_proc])
            cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            desc_sim = float(cosine_sim)
        except:
            # 如果 TF-IDF 失败，使用编辑距离作为备选
            desc_sim = 1 - Levenshtein.distance(desc_a_proc, desc_b_proc) / max(len(desc_a_proc), len(desc_b_proc), 1)

    # 物料名称相似度（权重 20%）
    name_sim = 0.0
    if name_a_proc and name_b_proc:
        name_sim = 1 - Levenshtein.distance(name_a_proc, name_b_proc) / max(len(name_a_proc), len(name_b_proc), 1)

    # 综合相似度（加权平均）
    overall_sim = 0.8 * desc_sim + 0.2 * name_sim

    return min(overall_sim, 1.0)


def calculate_semantic_similarity_bert(desc_a, desc_b, name_a, name_b):
    """使用中文预训练模型计算相似度"""
    if not HAS_TRANSFORMERS:
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)

    try:
        # 加载预训练模型（仅首次调用时加载）
        global tokenizer, bert_model
        if 'tokenizer' not in globals():
            tokenizer = AutoTokenizer.from_pretrained('bert-base-chinese')
        if 'bert_model' not in globals():
            bert_model = AutoModel.from_pretrained('bert-base-chinese')

        # 组合描述和名称
        text_a = f"{name_a} {desc_a}" if name_a and desc_a else (name_a or desc_a or "")
        text_b = f"{name_b} {desc_b}" if name_b and desc_b else (name_b or desc_b or "")

        # 编码文本
        inputs = tokenizer([text_a, text_b],
                          padding=True, truncation=True, max_length=128,
                          return_tensors="pt")

        with torch.no_grad():
            outputs = bert_model(**inputs)
            # 使用 [CLS] 标记的嵌入作为句子表示
            embeddings = outputs.last_hidden_state[:, 0, :].numpy()

        # 计算余弦相似度
        similarity = cosine_similarity([embeddings[0].flatten()], [embeddings[1].flatten()])[0][0]
        return float(similarity)
    except Exception as e:
        st.warning(f"⚠️ BERT 模型计算相似度时出错，回退到传统方法：{str(e)}")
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
            # 如果 KG 中记录了两个实体的关系，增强相似度
            if entity_b in kg[entity_a]['relations']:
                relation_strength = kg[entity_a]['relations'][entity_b]
                kg_boost = relation_strength * 0.2  # 最多增加 0.2 的相似度

        # 调整相似度
        enhanced_sim = min(base_sim + kg_boost, 1.0)
        return enhanced_sim

    return base_sim


def calculate_similarity(desc_a, desc_b, name_a, name_b, use_advanced=False):
    """计算两个物料的整体相似度"""
    if use_advanced and HAS_TRANSFORMERS:
        return calculate_knowledge_graph_enhanced_similarity(desc_a, desc_b, name_a, name_b)
    elif use_advanced and not HAS_TRANSFORMERS:
        st.warning("⚠️ 选择了高级相似度计算但缺少 transformers 库，使用传统方法")
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)
    else:
        return calculate_traditional_similarity(desc_a, desc_b, name_a, name_b)


def find_duplicates(data, threshold=0.7, use_advanced=False, progress_callback=None, stats_callback=None):
    """查找重复物料

    Args:
        data: 物料数据 DataFrame
        threshold: 相似度阈值
        use_advanced: 是否使用高级方法
        progress_callback: 进度回调函数，接收 (current, total, message, detail) 参数
        stats_callback: 统计回调函数，接收 (found_count, current_progress) 参数
    """
    results = []
    n = len(data)
    total_comparisons = n * (n - 1) // 2
    current_count = 0
    found_count = 0

    for i in range(n):
        row_a = data.iloc[i]
        name_a = row_a.get('物料名称', '')
        code_a = row_a.get('物料编码', '')

        # 每处理完一行，更新进度
        if progress_callback and i % 10 == 0:
            progress_callback(current_count, total_comparisons,
                            f"进度：{current_count/total_comparisons*100:.1f}%",
                            f"正在比对第 {i+1}/{n} 行物料：{code_a} - {name_a}")

        for j in range(i + 1, n):
            row_b = data.iloc[j]
            name_b = row_b.get('物料名称', '')
            code_b = row_b.get('物料编码', '')

            # 计算相似度
            sim_score = calculate_similarity(
                row_a.get('物料长描述', ''), row_b.get('物料长描述', ''),
                name_a, name_b,
                use_advanced=use_advanced
            )

            current_count += 1

            # 每次比较后更新进度 - 更频繁地更新
            if progress_callback and current_count % 20 == 0:
                detail = f"当前比对：{code_a} vs {code_b}"
                progress_callback(current_count, total_comparisons,
                                f"进度：{current_count/total_comparisons*100:.1f}%",
                                detail)

            # 只保留相似度超过阈值的结果
            if sim_score >= threshold:
                found_count += 1
                results.append({
                    '物料编码 A': code_a,
                    '物料名称 A': name_a,
                    '物料长描述 A': row_a.get('物料长描述', ''),
                    '物料编码 B': code_b,
                    '物料名称 B': name_b,
                    '物料长描述 B': row_b.get('物料长描述', ''),
                    '整体相似度分数': round(sim_score, 4),
                    '计算方法': '高级' if use_advanced and HAS_TRANSFORMERS else '传统'
                })

            # 定期更新统计
            if stats_callback and current_count % 50 == 0:
                progress_pct = f"{current_count/total_comparisons*100:.1f}%"
                stats_callback(found_count, progress_pct)

    # 按相似度降序排列
    results.sort(key=lambda x: x['整体相似度分数'], reverse=True)

    # 完成时调用回调
    if progress_callback:
        progress_callback(total_comparisons, total_comparisons,
                        f"完成！共发现 {found_count} 对相似物料",
                        "比对完成，正在排序结果...")

    # 最终统计更新
    if stats_callback:
        stats_callback(found_count, "100%")

    return results

    # 按相似度降序排列
    results.sort(key=lambda x: x['整体相似度分数'], reverse=True)

    # 完成时调用回调
    if progress_callback:
        progress_callback(total_comparisons, total_comparisons,
                        f"完成！共发现 {found_count} 对相似物料",
                        "比对完成，正在排序结果...")

    return results


def main():
    st.title("🧪 北元化工物料相似度对比平台")
    st.markdown("---")

    # 显示说明
    st.subheader("📋 平台使用说明")
    st.info("""
    **操作步骤：**
    1. 点击下方按钮下载物料导入模板
    2. 将物料数据填入 Excel 表格（需包含物料编码、物料名称、物料长描述三个字段）
    3. 上传填好的 Excel 文件
    4. 设置相似度阈值（默认 0.7，数值越大越相似）
    5. 选择计算方法：传统方法（快速）或高级方法（更准确，需安装 transformers）
    6. 点击"开始对比"获取相似物料列表
    7. 可下载对比结果 Excel 文件
    """)

    # 显示可用的相似度计算选项
    if HAS_TRANSFORMERS:
        sim_method = st.radio(
            "相似度计算方法",
            ('传统方法（快速）', '高级方法（更准确）'),
            help="高级方法使用中文预训练模型，准确度更高但速度稍慢"
        )
        use_advanced = sim_method == '高级方法（更准确）'
    else:
        st.info("💡 如需更准确的相似度计算，请安装 transformers 库：pip install transformers torch")
        use_advanced = False

    # 模板下载功能
    st.subheader("📁 模板下载")
    template_data = {
        '物料编码': ['M001', 'M002'],
        '物料名称': ['PVC 树脂 SG-5 级', '工业级 PVC 树脂 SG5 型'],
        '物料长描述': ['PVC 树脂 SG-5 级 工业用 质量标准 GB/T 5761-2006', '工业级 PVC 树脂 SG5 型 符合国家标准']
    }
    template_df = pd.DataFrame(template_data)

    # 将模板转换为 Excel 格式并提供下载
    from io import BytesIO
    def to_excel(df):
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Sheet1')
        processed_data = output.getvalue()
        return processed_data

    excel_data = to_excel(template_df)
    st.download_button(
        label="📄 下载物料导入模板",
        data=excel_data,
        file_name="北元物料导入模板.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    # 文件上传
    st.subheader("📁 上传物料数据")
    uploaded_file = st.file_uploader(
        "请上传包含物料编码、物料名称、物料长描述的 Excel 文件 (.xlsx/.xls)",
        type=['xlsx', 'xls'],
        accept_multiple_files=False
    )

    if uploaded_file is not None:
        # 读取上传的 Excel 文件
        try:
            df = pd.read_excel(uploaded_file)

            # 显示原始数据预览
            st.subheader("📊 数据预览")
            st.write(f"**总记录数：** {len(df)}")
            st.dataframe(df.head(), height=300)

            # 验证必要字段
            required_columns = ['物料编码', '物料名称', '物料长描述']
            missing_cols = [col for col in required_columns if col not in df.columns]

            if missing_cols:
                st.error(f"❌ 缺少必要字段：{missing_cols}")
                st.stop()
            else:
                st.success("✅ 必要字段齐全，可以进行相似度分析")

                # 设置相似度阈值
                st.subheader("⚙️ 参数设置")
                threshold = st.slider(
                    "相似度阈值",
                    min_value=0.0,
                    max_value=1.0,
                    value=0.7,
                    step=0.01,
                    help="只有相似度大于等于此值的物料对才会被输出"
                )

                # 开始分析按钮
                if st.button("🔍 开始对比相似物料", type="primary"):
                    # 创建进度条和状态文本
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    detail_text = st.empty()

                    # 定义进度回调函数
                    def update_progress(current, total, message, detail=None):
                        progress = current / total if total > 0 else 1.0
                        progress_bar.progress(progress)
                        status_text.text(f"进度：{progress*100:.1f}% ({current}/{total})")
                        if detail:
                            detail_text.text(f"{message} | {detail}")
                        else:
                            detail_text.text(message)

                    # 定义统计回调函数
                    stats_placeholder = st.empty()
                    def update_stats(found_count, progress):
                        stats_placeholder.markdown(f"**已发现相似物料对：** {found_count} 对 | **当前进度：** {progress}")

                    try:
                        with st.spinner("正在初始化比对任务..."):
                            # 计算总比对对数
                            n = len(df)
                            total_comparisons = n * (n - 1) // 2
                            status_text.text(f"准备开始，总比对对数：{total_comparisons:,}")
                            detail_text.text(f"数据行数：{n} 行")

                        # 创建详细统计信息面板
                        stats_container = st.container()
                        with stats_container:
                            stats_cols = st.columns(4)
                            stats_cols[0].metric("总物料数", f"{n}")
                            stats_cols[1].metric("需比对次数", f"{total_comparisons:,}")
                            stats_cols[2].metric("当前进度", "0%")
                            stats_cols[3].metric("已发现相似对", "0")

                        # 查找重复项
                        duplicates = find_duplicates(df, threshold, use_advanced,
                                                  progress_callback=update_progress,
                                                  stats_callback=update_stats)

                        # 比对完成，隐藏进度显示但保留统计
                        progress_bar.empty()
                        status_text.empty()
                        detail_text.empty()
                        stats_placeholder.empty()

                        # 更新最终统计
                        with stats_container:
                            stats_cols[2].metric("当前进度", "100%")
                            stats_cols[3].metric("已发现相似对", f"{len(duplicates)}")

                        if duplicates:
                            st.success(f"✅ 找到 {len(duplicates)} 对相似物料")

                            # 将结果转为 DataFrame
                            result_df = pd.DataFrame(duplicates)

                            # 显示结果预览
                            st.subheader("📈 相似物料分析结果")
                            st.dataframe(result_df, height=400)

                            # 提供下载结果
                            result_excel = to_excel(result_df)
                            st.download_button(
                                label="💾 下载分析结果",
                                data=result_excel,
                                file_name=f"北元物料相似度对比结果_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                            )

                            # 显示相似度分布统计
                            st.subheader("📊 相似度分布")
                            sim_scores = result_df['整体相似度分数'].tolist()

                            import matplotlib.pyplot as plt
                            fig, ax = plt.subplots(figsize=(10, 5))
                            ax.hist(sim_scores, bins=20, edgecolor='black')
                            ax.set_xlabel('相似度分数')
                            ax.set_ylabel('数量')
                            ax.set_title('相似物料相似度分数分布')
                            st.pyplot(fig)

                        else:
                            st.warning("⚠️ 未找到相似度达到阈值的物料对")

                    except Exception as e:
                        st.error(f"❌ 分析过程中出现错误：{str(e)}")

        except Exception as e:
            st.error(f"❌ 读取 Excel 文件时出错：{str(e)}")

    # 知识图谱管理部分（可选）
    st.subheader("🧠 知识图谱管理（可选高级功能）")
    kg_expander = st.expander("知识图谱配置和管理")
    with kg_expander:
        st.info("知识图谱可用于存储物料间的特殊关系，进一步提升相似度计算的准确性")

        # 简单的知识图谱展示
        kg = load_knowledge_graph()
        if kg:
            st.write(f"当前知识图谱包含 {len(kg)} 个实体")
            st.json(kg)
        else:
            st.write("当前没有加载的知识图谱")

        # 知识图谱上传功能（未来扩展）
        kg_file = st.file_uploader("上传知识图谱文件 (JSON)", type=['json'], key="kg_upload")
        if kg_file is not None:
            kg_data = json.load(kg_file)
            save_knowledge_graph(kg_data)
            st.success("✅ 知识图谱已更新")

    # 页面底部信息
    st.markdown("---")
    st.markdown("**北元化工物料相似度对比平台** | 专业解决物料编码重复问题 | 陕北元化工专用")

if __name__ == "__main__":
    main()
