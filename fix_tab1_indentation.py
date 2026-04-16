#!/usr/bin/env python3
"""逐行修复知识图谱tab1部分的缩进"""

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# 找到知识图谱部分的行范围
start_line_num = -1
end_line_num = -1

for i, line in enumerate(lines):
    if 'with tab1:' in line and start_line_num == -1:
        start_line_num = i
    elif 'with tab2:' in line and start_line_num != -1:
        end_line_num = i
        break

if start_line_num != -1 and end_line_num != -1:
    # 修复tab1部分的缩进
    # 从start_line_num开始，到end_line_num结束
    for i in range(start_line_num + 1, end_line_num):
        current_line = lines[i]
        stripped_line = current_line.lstrip()

        if stripped_line:  # 非空行
            # 计算正确缩进：从with tab1:的缩进级别开始（应为4个空格）
            # 我们需要确定当前代码块的层级
            current_indent = len(current_line) - len(stripped_line)

            # 修复逻辑：
            # 1. 如果是with语句，需要2个tab（8个空格）
            # 2. 如果是if/for语句，需要2个tab（8个空格）
            # 3. 如果是普通的代码语句，需要2个tab（8个空格）
            # 4. 嵌套的语句会进一步增加缩进

            # 重新计算正确的缩进（需要分析代码结构）
            # 先找出当前代码块层次
            base_indent = "    "  # 4个空格 - 相对于外部elif的缩进
            tab_block_indent = base_indent + "    "  # 8个空格 - tab内部的缩进

            # 看前面的行来判断当前行应该的缩进级别
            prev_line_idx = i - 1
            while prev_line_idx >= start_line_num:
                prev_line = lines[prev_line_idx].rstrip()
                prev_stripped = prev_line.lstrip()

                if prev_stripped:  # 不是空行
                    prev_indent_level = (len(prev_line) - len(prev_stripped)) // 4
                    current_indent_level = 0

                    # 如果是多行字符串的一部分（比如markdown），保持与前一行相同的缩进
                    if stripped_line.startswith((' ', '    ', '        ', '            ')) and \
                       (stripped_line.startswith('"""') or stripped_line.startswith("'''") or
                        prev_stripped.endswith(('"""', "'''")) or
                        ('<div class="metric-card">' in prev_stripped or '</div>' in prev_stripped)):

                        # 根据具体情况决定缩进
                        if stripped_line.startswith('label='):
                            # 对于st.download_button中的参数，应该与调用在同一级别
                            correct_indent = tab_block_indent + "    "  # 12个空格
                        elif stripped_line.startswith('data=') or stripped_line.startswith('file_name=') or stripped_line.startswith('mime=') or stripped_line.startswith('use_container_width='):
                            correct_indent = tab_block_indent + "        "  # 16个空格
                        else:
                            correct_indent = tab_block_indent
                    elif stripped_line.startswith('with ') or stripped_line.startswith('if ') or stripped_line.startswith('elif ') or stripped_line.startswith('else:') or stripped_line.startswith('for ') or stripped_line.startswith('while '):
                        # 像with, if, for等语句，缩进到tab块级别
                        correct_indent = tab_block_indent
                    elif stripped_line.startswith(('col1,', 'col2,', 'col3 =', 'st.')) and not stripped_line.startswith(('    st.', '        st.')):
                        # 列定义和st调用，缩进到tab块级别
                        correct_indent = tab_block_indent
                    else:
                        # 默认情况，保持tab块级别的缩进
                        correct_indent = tab_block_indent

                    lines[i] = correct_indent + stripped_line
                break

    # 特别处理复杂嵌套结构
    in_nested_block = False
    indent_stack = [2]  # 以tab块为基础(2个缩进级别)

    for i in range(start_line_num + 1, end_line_num):
        line = lines[i]
        stripped = line.lstrip()

        if not stripped:
            continue

        # 确定当前行的正确缩进
        current_base_indent = "    " * indent_stack[-1]

        if stripped.startswith(('with ', 'if ', 'for ', 'while ', 'def ', 'class ')) and ':' in stripped:
            # 这些语句需要在当前级别上
            lines[i] = current_base_indent + stripped
            indent_stack.append(indent_stack[-1] + 1)  # 下一行需要更深的缩进
        elif stripped.startswith('else:') or stripped.startswith('elif ') or stripped.startswith('except:') or stripped.startswith('finally:'):
            # 这些语句与对应的if/try对齐
            lines[i] = current_base_indent + stripped
            # 不改变缩进栈，因为下一行仍是相同缩进
        elif stripped.startswith('st.form_submit_button') or stripped.startswith('st.button') or stripped.startswith('st.') or stripped.startswith('export_df =') or stripped.startswith('export_data ='):
            # Streamlit调用和赋值语句
            lines[i] = current_base_indent + stripped
        elif stripped.startswith(('    ', '        ')) and ('<div class="metric-card">' in line or '</div>' in line):
            # HTML标签特殊处理
            lines[i] = current_base_indent + stripped
        else:
            # 其他普通语句
            lines[i] = current_base_indent + stripped

            # 检查是否是一个块的结束
            if stripped == 'st.markdown(\'</div>\', unsafe_allow_html=True)' or \
               stripped == 'st.success(' or stripped == 'st.error(' or stripped == 'st.info(':
                pass  # 这些不会结束代码块
            elif stripped.startswith('# 展示') or stripped.startswith('# 添加'):
                pass  # 注释也不会结束代码块
            else:
                # 重新分析上下文来确定是否需要减少缩进
                pass

    # 重写整个tab1块的缩进
    # 简单直接的方法：为每一行分配合适的缩进级别
    indent_level = 2  # 从tab1的内部开始 (8个空格)

    i = start_line_num + 1
    while i < end_line_num:
        line = lines[i]
        stripped = line.lstrip()

        if stripped:
            # 重置行内容，根据其类型给予适当缩进
            new_indent = ""

            # 分析行的类型并分配缩进
            if stripped.startswith(('with ', 'if ', 'for ', 'while ')) and ':' in stripped:
                new_indent = "    " * indent_level  # 8个空格
            elif stripped.startswith('else:') or stripped.startswith('elif:'):
                new_indent = "    " * indent_level  # 8个空格
            elif stripped.startswith('col1,') or stripped.startswith('st.markdown') or stripped.startswith('st.button') or stripped.startswith('kg_search =') or stripped.startswith('template_kg_') or stripped.startswith('refresh_btn'):
                new_indent = "    " * indent_level  # 8个空格
            elif stripped.startswith('st.download_button'):
                new_indent = "    " * indent_level  # 8个空格
            elif stripped.startswith(('label=', 'data=', 'file_name=', 'mime=')):
                # 这些是download_button的参数，应在下一级
                new_indent = "    " * (indent_level + 1)  # 12个空格
            elif stripped.startswith(('kg =', 'if kg')):
                new_indent = "    " * indent_level  # 8个空格
            elif stripped.startswith('entity_count =') or stripped.startswith('relation_count ='):
                new_indent = "    " * (indent_level + 1)  # 12个空格
            elif stripped.startswith('col1, col2 = st.columns'):
                new_indent = "    " * (indent_level + 1)  # 12个空格
            elif stripped.startswith('with col1:') or stripped.startswith('with col2:'):
                new_indent = "    " * (indent_level + 1)  # 12个空格
            elif stripped.startswith('st.markdown') and 'metric-card' in stripped:
                new_indent = "    " * (indent_level + 2)  # 16个空格
            elif stripped.startswith(('st.success(', 'st.info(', 'st.error(')):
                new_indent = "    " * (indent_level + 1)  # 12个空格
            elif stripped.startswith(('filtered_entities =', 'for ent_id,')):
                new_indent = "    " * (indent_level + 1)  # 12个空格
            elif stripped.startswith(('if not kg_search', 'filtered_entities.append')):
                new_indent = "    " * (indent_level + 2)  # 16个空格
            elif stripped.startswith(('st.dataframe(', 'st.markdown("####')):
                new_indent = "    " * (indent_level + 1)  # 12个空格
            else:
                new_indent = "    " * indent_level  # 默认8个空格

            lines[i] = new_indent + stripped

        i += 1

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print("知识图谱tab1部分缩进已修复")