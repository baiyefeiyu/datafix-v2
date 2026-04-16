#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 我们需要完全重新组织main函数，清理混乱的部分
# 先找到main函数的正确部分，去掉所有重复和混乱的代码

lines = content.split('\n')
new_lines = []

in_main = False
skip_lines = False
skip_start_line = -1
skip_end_line = -1

for i, line in enumerate(lines):
    # 检查是否在main函数内
    if 'def main():' in line:
        in_main = True
        new_lines.append(line)
        continue

    if in_main and 'with st.sidebar:' in line:
        # 从这里开始是正常的代码，不再跳过
        skip_lines = False
        new_lines.append(line)
        continue

    # 如果遇到了混乱的重复配置，开始跳过
    if in_main and ('# 设置页面配置 - 采用宽屏模式' in line and i > 470) and skip_start_line == -1:
        skip_lines = True
        skip_start_line = i
        continue

    if skip_lines:
        # 检查何时停止跳过
        if 'with st.sidebar:' in line:
            skip_lines = False
            skip_end_line = i
            new_lines.append(line)
            continue
        else:
            continue

    # 不在跳过范围内，添加行
    if not skip_lines or not in_main:
        new_lines.append(line)

    # 如果到达main函数的结尾标志，退出main状态
    if in_main and line.strip().startswith('if __name__'):
        in_main = False

# 重新组装内容
cleaned_content = '\n'.join(new_lines)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(cleaned_content)

print("已完成main函数的重组和清理")