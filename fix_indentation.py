#!/usr/bin/env python3
"""修复知识图谱部分的缩进错误"""

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 找到知识图谱部分的开始和结束位置
start_pattern = r'elif selected_nav == "🧠 知识图谱":.*?tab1, tab2, tab3 = st\.tabs\(\["📊 管理", "📥 导入", "✏️ 手动编辑"\]\)'
end_pattern = r'\n\s+with tab2:'

# 获取知识图谱部分的起始位置
match_start = re.search(start_pattern, content, re.DOTALL)
match_end = re.search(end_pattern, content)

if match_start and match_end:
    start_pos = match_start.end()
    end_pos = match_end.start()

    # 提取知识图谱部分（tab1的内容）
    kg_part = content[start_pos:end_pos]

    # 修复缩进 - 每行减少4个空格（因为我们知道前面应该是2个tab的缩进级别）
    lines = kg_part.split('\n')
    fixed_lines = []

    for line in lines:
        # 检查行的缩进级别，如果是过度缩进则修复
        stripped = line.lstrip()
        if stripped:  # 非空行
            # 计算当前缩进级别（每4个空格为一级）
            current_indent = len(line) - len(stripped)

            # 我们期望的是相对tabs的缩进级别，修复过度缩进
            # 正确的缩进应该是相对于elif selected_nav == "🧠 知识图谱":的4个空格
            if current_indent > 4:
                # 修复为4个空格的缩进
                fixed_lines.append('    ' + stripped)
            else:
                fixed_lines.append(line)
        else:
            fixed_lines.append(line)

    fixed_kg_part = '\n'.join(fixed_lines)

    # 重新组合文件内容
    updated_content = content[:start_pos] + fixed_kg_part + content[end_pos:]

    # 写回文件
    with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
        f.write(updated_content)

    print("知识图谱部分缩进已修复")
else:
    print("未能找到知识图谱部分")