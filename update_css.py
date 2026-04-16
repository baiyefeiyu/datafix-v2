#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义新的CSS样式
new_css = '''def main():
    # 自定义CSS样式 - 符合To B系统规范
    st.markdown("""
    <style>
    /* 强制全局浅色背景 */
    .stApp {
        background-color: #f8fafc !important;
    }

    .main {
        background-color: #f8fafc !important;
    }

    /* 确保主要内容区域背景色 */
    .main .block-container {
        background-color: #f8fafc !important;
    }

    /* 内容卡片背景 */
    .main .block-container > div:nth-child(2) {
        background-color: #ffffff !important;
        border-radius: 8px;
        padding: 20px;
        margin: 0 10px;
        border: 1px solid #e2e8f0;
    }

    /* 侧边栏背景 */
    [data-testid="stSidebar"] {
        background-color: #f1f5f9 !important;
    }

    /* 文字颜色确保可读性 */
    .main *, [data-testid="stSidebar"] * {
        color: #1e293b !important;
    }

    /* 按钮样式 */
    .stButton > button {
        color: #3b82f6 !important;
        background-color: #ffffff !important;
        border: 1px solid #3b82f6 !important;
    }

    .stButton > button:hover {
        color: #ffffff !important;
        background-color: #3b82f6 !important;
    }

    /* 信息提示框背景 */
    .stInfo, .stSuccess, .stWarning, .stError,
    [data-testid="stTooltip"] {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        color: #1e293b !important;
    }

    /* 模块和卡片样式 */
    .module-card, .filter-section, .results-section {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        color: #1e293b !important;
    }

    /* 输入框样式 */
    .stTextInput input, .stTextArea textarea, .stSelectbox input {
        background-color: #ffffff !important;
        color: #1e293b !important;
        border: 1px solid #cbd5e1 !important;
    }
    </style>
    """, unsafe_allow_html=True)'''

# 替换CSS部分
# 从 "def main():" 开始，到 "</style>" 结束
pattern = r'def main\(\):\s*# 自定义CSS样式.*?</style>\s*""", unsafe_allow_html=True\)'
new_content = re.sub(pattern, new_css, content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("CSS样式已更新成功")