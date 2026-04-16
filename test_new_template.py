#!/usr/bin/env python3
"""
测试新物料模版格式
"""
import pandas as pd

# 创建测试数据
test_data = {
    '大类编码': ['01', '01', '01', '02'],
    '大类名称': ['化工原料', '化工原料', '化工原料', '包装材料'],
    '中类编码': ['0101', '0101', '0101', '0201'],
    '中类名称': ['树脂', '树脂', '树脂', '塑料包装'],
    '小类编码': ['010101', '010101', '010101', '020101'],
    '小类名称': ['PVC 树脂', 'PVC 树脂', 'PVC 树脂', '塑料薄膜'],
    '物料编码': ['M001', 'M002', 'M003', 'M004'],
    '物料名称': ['PVC 树脂 SG-5 级', 'PVC 树脂 SG-3 级', 'PVC 树脂 SG-5 级 优等品', 'PE 拉伸膜'],
    '计量单位': ['吨', '吨', '吨', '千克'],
    '物料描述': ['PVC 树脂 SG-5 级 工业用 GB/T 5761-2006',
                'PVC 树脂 SG-3 级 工业用 GB/T 5761-2006',
                'PVC 树脂 SG-5 级 优等品 白色粉末',
                'PE 拉伸膜 透明 食品包装用 厚度 0.02mm']
}

df = pd.DataFrame(test_data)

print("=" * 60)
print("新物料模版格式测试")
print("=" * 60)
print(f"\n测试数据形状：{df.shape}")
print(f"\n字段列表：{list(df.columns)}")
print(f"\n数据预览:")
print(df.to_string())

# 验证字段完整性
required_fields = ['大类编码', '大类名称', '中类编码', '中类名称',
                   '小类编码', '小类名称', '物料编码', '物料名称',
                   '计量单位', '物料描述']

missing = [f for f in required_fields if f not in df.columns]
if missing:
    print(f"\n错误：缺少字段 {missing}")
else:
    print(f"\n成功：所有 {len(required_fields)} 个必需字段都存在")

# 测试分组逻辑
print("\n" + "=" * 60)
print("按小类编码分组测试")
print("=" * 60)
groups = df.groupby('小类编码')
for name, group in groups:
    print(f"\n小类 {name}: {len(group)} 条物料")
    print(group[['物料编码', '物料名称']].to_string(index=False))

print("\n" + "=" * 60)
print("测试完成!")
print("=" * 60)
