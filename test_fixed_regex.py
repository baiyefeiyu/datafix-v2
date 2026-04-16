#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试修复后的正则表达式效果"""

import re
import jieba

def test_fixed_preprocess_text(text):
    """测试修复后的文本预处理函数"""
    if not text or text == '':
        return ''

    import re
    text = str(text)

    print(f"原始文本: '{text}'")

    # 处理"数字+点号+单位"的模式，如"72.mm" -> "72mm"
    original_text = text
    text = re.sub(r'(\d)\.+(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)
    if original_text != text:
        print(f"数字+点号+单位处理后: '{text}'")
        original_text = text

    # 处理连续的多个点号（非小数点）, 如 "72...mm" -> "72mm"
    text = re.sub(r'(\d)\.{2,}(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)
    if original_text != text:
        print(f"连续点号处理后: '{text}'")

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
    print("=" * 50)
    return result

# 测试用例
test_cases = [
    "自封胶带 72mm",
    "自封胶带 72.mm",    # 应该变为 "自封胶带 72mm"
    "自封胶带 7.2mm",    # 应该保持不变
    "自封胶带72mm",
    "自封胶带.72mm",     # 应该保持不变
    "自封胶带 72..mm",   # 应该变为 "自封胶带 72mm"
    "自封胶带 72...mm",  # 应该变为 "自封胶带 72mm"
    "PVC树脂 20kg",
    "PVC树脂 20.kg",     # 应该变为 "PVC树脂 20kg"
    "PVC树脂 2.5kg",     # 应该保持不变
]

print("测试修复后的预处理函数:")
for case in test_cases:
    test_fixed_preprocess_text(case)