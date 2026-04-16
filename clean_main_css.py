#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 清理main函数中的重复CSS样式部分，只保留最重要的设置页面配置部分
cleaned_content = content

# 移除main函数中的CSS部分（从 # 强制应用完全控制的浅色主题 到 ), unsafe_allow_html=True) 的部分
css_in_main_pattern = r'    # 强制应用完全控制的浅色主题.*?\), unsafe_allow_html=True\)\n\n'
cleaned_content = re.sub(css_in_main_pattern, '', cleaned_content, flags=re.DOTALL)

# 确保在main函数中设置页面配置部分存在
# 检查是否存在页面配置
if "st.set_page_config" not in cleaned_content[470:550]:  # 在main函数开始附近检查
    # 插入页面配置
    main_start = "def main():"
    page_config = """
def main():
    # 设置页面配置 - 采用宽屏模式以便更好地展示内容
    st.set_page_config(
        page_title="北元化工物料相似度对比平台",
        page_icon="🧪",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # 左侧导航栏
"""
    cleaned_content = cleaned_content.replace(main_start, page_config)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(cleaned_content)

print("已清理main函数中的重复CSS部分，保留页面配置")