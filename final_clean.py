#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 找到两个CSS部分的边界，只保留第一部分并清理main函数中的重复部分
parts = content.split('# 强制应用完全控制的浅色主题')

# 保留第一部分（从开头到main函数之前的CSS）
first_part = parts[0] + '# 强制应用完全控制的浅色主题' + parts[1].split('), unsafe_allow_html=True)')[0] + '), unsafe_allow_html=True)\n\n'

# 获取main函数后面的其余部分（从# 左侧导航栏开始）
rest_content = content.split('# 左侧导航栏', 1)[1]
full_rest = '# 左侧导航栏' + rest_content

# 合并内容，确保只保留第一个CSS块
final_content = first_part + full_rest

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(final_content)

print("已完成清理，仅保留文件开头的CSS样式块")