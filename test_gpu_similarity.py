#!/usr/bin/env python3
"""
测试 GPU 相似度计算性能
对比 CPU 和 GPU 的速度差异
"""
import sys
sys.path.insert(0, 'src')

from gpu_similarity import gpu_engine, calculate_traditional_similarity
import pandas as pd
import time

# 创建测试数据
test_data = {
    '物料编码': [f'M{i:04d}' for i in range(1, 51)],
    '物料名称': [
        'PVC 树脂 SG-5 型', '聚氯乙烯树脂 SG5', 'PVC 颗粒工业级',
        '碳酸钙粉末 200 目', '石灰石粉 325 目', '重质碳酸钙',
        '增塑剂 DOP', '邻苯二甲酸二辛酯', '塑化剂 DOP 工业级',
        '稳定剂铅盐', 'PVC 热稳定剂', '复合稳定剂',
    ] * 4 + ['额外物料'] * 2,
    '物料长描述': [
        '白色粉末，用于管材生产，粘度标准 SG-5',
        '聚氯乙烯树脂，SG-5 级别，工业用途',
        'PVC 塑料颗粒，适用于挤出成型',
        '细度 200 目，白色粉末，用于填料',
        '石灰石研磨粉末，325 目细度',
        '重钙粉末，建材填料使用',
        '无色透明油状液体，PVC 增塑',
        'DOP 增塑剂，适用于 PVC 制品',
        '邻苯二甲酸酯类塑化剂',
        '铅基稳定剂，用于 PVC 加工',
        'PVC 专用热稳定剂',
        '铅盐复合稳定剂',
    ] * 4 + ['额外物料描述'] * 2
}

df = pd.DataFrame(test_data)
print(f"测试数据：{len(df)} 条物料")

# 测试 GPU 计算
print("\n" + "=" * 50)
print("GPU 相似度计算测试")
print("=" * 50)

# 预加载模型
print("加载模型到 GPU...")
gpu_engine.load_model()

# 计算相似度
print("开始 GPU 批量计算...")
start = time.time()
results_gpu = gpu_engine.find_similar_pairs(df, threshold=0.5)
gpu_time = time.time() - start

print(f"GPU 耗时：{gpu_time:.3f}秒")
print(f"找到 {len(results_gpu)} 对相似物料")

if results_gpu:
    print(f"\n前 5 对相似物料:")
    for r in results_gpu[:5]:
        print(f"  {r['name_a']} <-> {r['name_b']}: {r['similarity']:.4f}")

# 测试 CPU 计算
print("\n" + "=" * 50)
print("CPU 传统方法计算测试")
print("=" * 50)

print("开始 CPU 逐个计算...")
start = time.time()
results_cpu = []
n = len(df)
for i in range(n):
    for j in range(i + 1, n):
        sim = calculate_traditional_similarity(
            df.iloc[i].get('物料长描述', ''),
            df.iloc[j].get('物料长描述', ''),
            df.iloc[i].get('物料名称', ''),
            df.iloc[j].get('物料名称', '')
        )
        if sim >= 0.5:
            results_cpu.append({
                'index_a': i,
                'index_b': j,
                'name_a': df.iloc[i].get('物料名称', ''),
                'name_b': df.iloc[j].get('物料名称', ''),
                'similarity': sim
            })
cpu_time = time.time() - start

print(f"CPU 耗时：{cpu_time:.3f}秒")
print(f"找到 {len(results_cpu)} 对相似物料")

if results_cpu:
    print(f"\n前 5 对相似物料:")
    for r in results_cpu[:5]:
        print(f"  {r['name_a']} <-> {r['name_b']}: {r['similarity']:.4f}")

# 性能对比
print("\n" + "=" * 50)
print("性能对比")
print("=" * 50)
print(f"GPU 速度：{gpu_time:.3f}秒")
print(f"CPU 速度：{cpu_time:.3f}秒")
print(f"加速比：{cpu_time / gpu_time:.1f}x")

# GPU 状态
print("\n" + "=" * 50)
print("GPU 状态")
print("=" * 50)
print(gpu_engine.get_gpu_info())

print("\n✅ 测试完成!")
