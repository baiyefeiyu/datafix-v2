#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试正则表达式效果"""

import re
import jieba

def test_preprocess_text(text):
    """测试文本预处理函数"""
    if not text or text == '':
        return ''

    import re
    text = str(text)

    print(f"原始文本: '{text}'")

    # 处理数字与单位之间的多余点号，但保留小数点
    # 如："72.mm" -> "72mm", "7.2mm" -> "7.2mm" (不变)
    original_text = text
    text = re.sub(r'(\d)\.+(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)

    if original_text != text:
        print(f"正则替换后: '{text}'")
    else:
        print(f"正则未匹配: '{text}'")

    # 使用jieba进行中文分词
    words = jieba.lcut(text)
    print(f"分词结果: {words}")

    # 去除常见的标点符号和无意义词
    stopwords = {'的', '和', '与', '及', '在', '是', '有', '为', '中', '等', '之', '上', '下', '内', '外',
                 ' ', '', '-', '_', '—', '－', '　'}
    filtered_words = [word.strip() for word in words if word.strip() not in stopwords]
    print(f"过滤停用词后: {filtered_words}")

    result = ' '.join(filtered_words)
    print(f"最终结果: '{result}'")
    print("-" * 40)
    return result

# 测试用例
test_cases = [
    "自封胶带 72mm",
    "自封胶带 72.mm",
    "自封胶带 7.2mm",
    "自封胶带72mm",
    "自封胶带.72mm",
    "自封胶带 72..mm"
]

for case in test_cases:
    test_preprocess_text(case)