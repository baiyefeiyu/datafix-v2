import pandas as pd
import numpy as np
import jieba
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import Levenshtein
import os
from pathlib import Path

def preprocess_text(text):
    """文本预处理函数"""
    if pd.isna(text) or text == '':
        return ''

    # 使用jieba进行中文分词
    words = jieba.lcut(str(text))

    # 去除常见的标点符号和无意义词
    stopwords = {'的', '和', '与', '及', '在', '是', '有', '为', '中', '等', '之', '上', '下', '内', '外',
                 ' ', '', '-', '_', '—', '－', '　'}
    filtered_words = [word.strip() for word in words if word.strip() not in stopwords]

    return ' '.join(filtered_words)

def calculate_similarity(desc_a, desc_b, name_a, name_b):
    """计算两个物料的整体相似度"""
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

    return min(overall_sim, 1.0)  # 限制在0-1范围内

def find_duplicates(data, threshold=0.7):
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
                row_a.get('物料名称', ''), row_b.get('物料名称', '')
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
                    '整体相似度分数': round(sim_score, 4)
                })

    # 按相似度降序排列
    results.sort(key=lambda x: x['整体相似度分数'], reverse=True)
    return results

# 创建测试数据
test_data = {
    '物料编码': ['M001', 'M002', 'M003', 'M004', 'M005'],
    '物料名称': ['PVC树脂SG-5级', '工业级PVC树脂SG5型', '聚氯乙烯SG-5', '烧碱液', '氢氧化钠溶液'],
    '物料长描述': [
        'PVC树脂SG-5级 工业用 质量标准GB/T 5761-2006',
        '工业级PVC树脂SG5型 符合国家标准',
        '聚氯乙烯SG-5级通用型树脂 电石法生产',
        '氢氧化钠水溶液 浓度32% 工业级',
        '工业级氢氧化钠溶液 NaOH含量32%'
    ]
}

df = pd.DataFrame(test_data)
print("测试数据:")
print(df)
print("\n" + "="*60)

# 测试相似度计算
print("查找相似物料 (阈值0.7):")
duplicates = find_duplicates(df, threshold=0.7)
for dup in duplicates:
    print(f"\n相似物料对 (相似度: {dup['整体相似度分数']})")
    print(f"  物料A: {dup['物料编码A']} | {dup['物料名称A']} | {dup['物料长描述A']}")
    print(f"  物料B: {dup['物料编码B']} | {dup['物料名称B']} | {dup['物料长描述B']}")

print(f"\n总共找到 {len(duplicates)} 对相似物料")

# 创建物料导入模板
template_data = {
    '物料编码': ['', ''],
    '物料名称': ['', ''],
    '物料长描述': ['', '']
}
template_df = pd.DataFrame(template_data)

# 保存测试数据和模板
os.makedirs('test_data', exist_ok=True)
df.to_excel('test_data/test_materials.xlsx', index=False)
template_df.to_excel('test_data/北元物料导入模板.xlsx', index=False)

print(f"\n✓ 测试完成！")
print(f"✓ 测试数据已保存至: test_data/test_materials.xlsx")
print(f"✓ 物料导入模板已保存至: test_data/北元物料导入模板.xlsx")