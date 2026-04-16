#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义清理main函数中的CSS部分的模式，从 # 强制应用完全控制的浅色主题 开始，到 ), unsafe_allow_html=True) 结束
pattern = r'\s*# 强制应用完全控制的浅色主题.*?unsafe_allow_html=True\)\n\n'

# 进行替换
cleaned_content = re.sub(pattern, '', content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(cleaned_content)

print("已移除main函数中的CSS部分，仅保留文件开头的样式")