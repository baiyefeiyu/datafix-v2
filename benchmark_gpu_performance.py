#!/usr/bin/env python3
"""
大规模 GPU 性能测试
展示 GPU 在大数据量下的优势
"""
import sys
sys.path.insert(0, 'src')

from gpu_similarity import gpu_engine, calculate_traditional_similarity
import pandas as pd
import time
import torch

# 创建更大数据量的测试数据
def generate_test_data(n=200):
    """生成测试数据"""
    base_names = [
        'PVC 树脂 SG-5 型', '聚氯乙烯树脂 SG5', 'PVC 颗粒工业级', 'PVC 粉料',
        '碳酸钙粉末 200 目', '石灰石粉 325 目', '重质碳酸钙', '轻钙粉末',
        '增塑剂 DOP', '邻苯二甲酸二辛酯', '塑化剂 DOP 工业级', 'DOP 增塑剂',
        '稳定剂铅盐', 'PVC 热稳定剂', '复合稳定剂', '钙锌稳定剂',
        '钛白粉金红石型', '二氧化钛 Rutile', '钛白粉锐钛型',
        '炭黑 N330', '碳黑粉末', '颜料炭黑',
    ]
    base_descs = [
        '白色粉末，用于管材生产，粘度标准 SG-5',
        '聚氯乙烯树脂，SG-5 级别，工业用途',
        'PVC 塑料颗粒，适用于挤出成型',
        '白色细粉，注塑级 PVC 原料',
        '细度 200 目，白色粉末，用于填料',
        '石灰石研磨粉末，325 目细度',
        '重钙粉末，建材填料使用',
        '轻质碳酸钙，高白度填料',
        '无色透明油状液体，PVC 增塑',
        'DOP 增塑剂，适用于 PVC 制品',
        '邻苯二甲酸酯类塑化剂',
        '液体增塑剂，环保型',
        '铅基稳定剂，用于 PVC 加工',
        'PVC 专用热稳定剂',
        '铅盐复合稳定剂',
        '环保钙锌复合稳定剂',
        '金红石型钛白粉，高遮盖力',
        '二氧化钛，涂料级',
        '锐钛型钛白粉，通用级',
        '橡胶用炭黑，补强剂',
        '细炭黑粉末，着色用',
        '颜料级炭黑，高黑度',
    ]

    data = {
        '物料编码': [f'M{i:04d}' for i in range(1, n+1)],
        '物料名称': [base_names[i % len(base_names)] for i in range(n)],
        '物料长描述': [base_descs[i % len(base_descs)] for i in range(n)]
    }
    return pd.DataFrame(data)

# 测试不同数据量
sizes = [50, 100, 200]

print("=" * 70)
print("GPU vs CPU 性能对比测试 - 物料相似度计算")
print("=" * 70)

results = []

for size in sizes:
    df = generate_test_data(size)
    n_pairs = size * (size - 1) // 2

    print(f"\n{'='*70}")
    print(f"数据量：{size} 条物料 (共 {n_pairs} 对比较)")
    print(f"{'='*70}")

    # GPU 测试
    if size == sizes[0]:
        # 首次加载模型
        print("\n[GPU] 加载模型...")
        gpu_engine.load_model()

    # 预热带（首次运行包含编译开销）
    if size == sizes[0]:
        _ = gpu_engine.find_similar_pairs(df.head(10), threshold=0.9)

    torch.cuda.empty_cache()

    start = time.time()
    results_gpu = gpu_engine.find_similar_pairs(df, threshold=0.7)
    gpu_time = time.time() - start

    print(f"[GPU] 耗时：{gpu_time:.3f}秒 | 找到 {len(results_gpu)} 对相似物料")

    # CPU 测试（仅小数据量）
    if size <= 100:
        start = time.time()
        results_cpu = []
        for i in range(len(df)):
            for j in range(i + 1, len(df)):
                sim = calculate_traditional_similarity(
                    df.iloc[i].get('物料长描述', ''),
                    df.iloc[j].get('物料长描述', ''),
                    df.iloc[i].get('物料名称', ''),
                    df.iloc[j].get('物料名称', '')
                )
                if sim >= 0.7:
                    results_cpu.append({'similarity': sim})
        cpu_time = time.time() - start
        print(f"[CPU] 耗时：{cpu_time:.3f}秒 | 找到 {len(results_cpu)} 对相似物料")

        speedup = cpu_time / gpu_time if gpu_time > 0 else float('inf')
        print(f"[加速比] {speedup:.1f}x")

        results.append({
            'size': size,
            'gpu_time': gpu_time,
            'cpu_time': cpu_time,
            'speedup': speedup
        })
    else:
        results.append({
            'size': size,
            'gpu_time': gpu_time,
            'cpu_time': None,
            'speedup': None
        })

# 总结
print(f"\n{'='*70}")
print("性能测试总结")
print(f"{'='*70}")
print(f"{'数据量':<10} | {'GPU 时间':<12} | {'CPU 时间':<12} | {'加速比':<10}")
print(f"{'-'*70}")
for r in results:
    cpu_str = f"{r['cpu_time']:.3f}s" if r['cpu_time'] else "N/A"
    speedup_str = f"{r['speedup']:.1f}x" if r['speedup'] else "N/A"
    print(f"{r['size']:<10} | {r['gpu_time']:<12.3f} | {cpu_str:<12} | {speedup_str:<10}")

# GPU 状态
print(f"\n{'='*70}")
print("GPU 状态")
print(f"{'='*70}")
print(gpu_engine.get_gpu_info())

# 预测更大规模
print(f"\n{'='*70}")
print(" extrapolation 预测")
print(f"{'='*70}")
if len(results) > 0 and results[0]['gpu_time']:
    # 基于 GPU 时间预测
    base_time = results[0]['gpu_time'] / (50 * 49 / 2)  # 每对比较时间
    for test_size in [500, 1000]:
        n_pairs = test_size * (test_size - 1) // 2
        predicted_time = base_time * n_pairs
        print(f"{test_size} 条物料 ({n_pairs:.0f}对): 预计 {predicted_time:.1f}秒 ({predicted_time/60:.1f}分钟)")

print("\n✅ 测试完成!")
