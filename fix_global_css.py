#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义修复后的全局样式部分，在文件开头只保留最基本的样式
fixed_global_css = '''# 强制应用浅色主题
st.markdown("""
<style>
/* 基础全局样式重置 */
*, *::before, *::after {
    background-color: #f8fafc !important;
    color: #1e293b !important;
    border-color: #cbd5e1 !important;
}

/* 确保根元素样式 */
html, body, .stApp, .main {
    background-color: #f8fafc !important;
    color: #1e293b !important;
}

/* 特定组件基础样式 */
[data-testid="stSidebar"] {
    background-color: #f1f5f9 !important;
}
</style>
""", unsafe_allow_html=True)

# 设置页面配置 - 采用宽屏模式以便更好地展示内容
st.set_page_config(
    page_title="北元化工物料相似度对比平台",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded"
)'''

# 替换文件开头的样式部分 - 找到从 # 强制应用浅色主题 开始到 st.set_page_config 结束的部分
pattern = r'# 强制应用浅色主题.*?initial_sidebar_state="expanded"\s*\n\)'

# 进行替换
new_content = re.sub(pattern, fixed_global_css, content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("已修复文件开头的全局样式，移除了可能导致冲突的样式定义")