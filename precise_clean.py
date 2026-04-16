#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义一个简单的页面头部部分，移除所有main函数内的CSS样式
simple_header = '''def main():
    # 设置页面配置 - 采用宽屏模式以便更好地展示内容
    st.set_page_config(
        page_title="北元化工物料相似度对比平台",
        page_icon="🧪",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # 左侧导航栏'''

# 找到main函数的开始和结束部分的CSS，然后替换成简单的版本
pattern = r'(def main\(\):.*?)\), unsafe_allow_html=True\)\n\n\s*# 左侧导航栏'
new_content = re.sub(pattern, simple_header, content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("已精确定位并移除main函数内的CSS部分")