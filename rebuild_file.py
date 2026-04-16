#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 分割文件内容 - 第一部分是从头到设置页面配置结束
first_part = content.split('    # 左侧导航栏')[0]

# 第二部分是从 # 左侧导航栏开始的所有其他内容
rest_part = '    # 左侧导航栏' + content.split('    # 左侧导航栏', 1)[1]

# 最终组合 - 只保留最重要的部分，确保没有重复的CSS
final_content = first_part + rest_part

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(final_content)

print("已重建文件，移除main函数中多余的CSS部分")