#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义新的main函数部分，包含额外的CSS和JavaScript
new_main_section = '''def main():
    # 设置页面配置 - 采用宽屏模式以便更好地展示内容，并明确设置主题
    st.set_page_config(
        page_title="北元化工物料相似度对比平台",
        page_icon="🧪",
        layout="wide",
        initial_sidebar_state="expanded",
        # 明确设置浅色主题
    )

    # 强制禁用暗色模式的JavaScript和CSS
    st.markdown("""
    <style>
    /* 强制禁用所有暗色模式 */
    * {
        -webkit-filter: none !important;
        filter: none !important;
    }

    /* 强制全局浅色背景 - 覆盖任何暗色主题 */
    html, body, .stApp, .main {
        background-color: #f8fafc !important;
        color: #1e293b !important;
    }

    /* 覆盖CSS变量，确保浅色主题 */
    :root {
        --primary-color: #3b82f6;
        --background-color: #f8fafc;
        --secondary-background-color: #ffffff;
        --text-color: #1e293b;
        --text-color-light: #64748b;
    }

    /* 强制覆盖暗色模式 */
    @media (prefers-color-scheme: dark) {
        html, body, .stApp, .main {
            background-color: #f8fafc !important;
            color: #1e293b !important;
        }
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

    /* Streamlit容器背景色 */
    [data-testid="stVerticalBlock"], [data-testid="stHorizontalBlock"], [data-testid="stContainer"] {
        background-color: transparent !important;
    }

    /* 移除任何潜在的暗色滤镜 */
    [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stToolbar"] {
        background-color: #f8fafc !important;
    }
    </style>
    <script>
    // JavaScript 确保禁用暗色模式
    document.addEventListener('DOMContentLoaded', function() {
        const style = document.createElement('style');
        style.innerHTML = `
            * {
                -webkit-filter: none !important;
                filter: none !important;
            }
            body, html {
                background-color: #f8fafc !important;
                color: #1e293b !important;
            }
        `;
        document.head.appendChild(style);

        // 强制覆盖所有元素的暗色模式
        document.body.style.backgroundColor = '#f8fafc';
        document.body.style.color = '#1e293b';
    });
    </script>
    """, unsafe_allow_html=True)'''

# 替换main函数部分
pattern = r'def main\(\):(?:.|\n)*?</style>\s*""", unsafe_allow_html=True\)'
new_content = re.sub(pattern, new_main_section, content, flags=re.MULTILINE)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Main函数CSS和JS部分已更新成功")