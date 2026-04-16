#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义完整的CSS样式部分
new_css_section = '''    # 强制禁用暗色模式的JavaScript和CSS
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

    /* 内容卡片背景 - 保持白色以提供层次感 */
    .main .block-container > div:nth-child(2) {
        background-color: #ffffff !important;
        border-radius: 8px;
        padding: 20px;
        margin: 0 10px;
        border: 1px solid #e2e8f0;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    }

    /* 侧边栏背景 - 保持淡蓝色以提供区分 */
    [data-testid="stSidebar"] {
        background-color: #f1f5f9 !important;
    }

    /* 确保侧边栏所有元素有正确的颜色 */
    [data-testid="stSidebar"] * {
        color: #1e293b !important;
        fill: #1e293b !important;
    }

    /* 确保侧边栏文字颜色 */
    [data-testid="stSidebar"] .stMarkdown *,
    [data-testid="stSidebar"] .stText *,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] .stSelectbox label,
    [data-testid="stSidebar"] .stRadio label {
        color: #1e293b !important;
    }

    /* 确保所有SVG图标可见 */
    [data-testid="stSidebar"] svg {
        fill: #1e293b !important;
    }

    /* 文字颜色确保可读性 */
    .main * {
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
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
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

    /* 表格样式 - 保持可读性 */
    table {
        background-color: #ffffff !important;
        color: #1e293b !important;
    }

    /* 确保所有文本有足够对比度 */
    [data-testid="stText"], [data-testid="stMarkdown"], [data-testid="stAlert"], .stAlert {
        color: #1e293b !important;
    }

    /* 侧边栏radio按钮颜色 */
    [data-testid="stSidebar"] [data-testid="stRadio"] input[type="radio"] + label,
    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #1e293b !important;
    }
    </style>
    <script>
    // JavaScript 确保禁用暗色模式并强制文本颜色
    document.addEventListener(\'DOMContentLoaded\', function() {
        const style = document.createElement(\'style\');
        style.innerHTML = `
            * {
                -webkit-filter: none !important;
                filter: none !important;
                color: #1e293b !important;
            }
            body, html {
                background-color: #f8fafc !important;
                color: #1e293b !important;
            }
            [data-testid="stSidebar"] * {
                color: #1e293b !important;
            }
            [data-testid="stSidebar"] svg {
                fill: #1e293b !important;
            }
        `;
        document.head.appendChild(style);

        // 遍历所有元素，确保文字颜色
        const elements = document.querySelectorAll(\'*\');
        elements.forEach(function(element) {
            if (element.tagName !== \'STYLE\' && element.tagName !== \'SCRIPT\') {
                element.style.setProperty(\'color\', \'#1e293b\', \'important\');
            }
        });

        // 强制覆盖所有元素的暗色模式
        document.body.style.backgroundColor = \'#f8fafc\';
        document.body.style.color = \'#1e293b\';
    });
    </script>
    """, unsafe_allow_html=True)'''

# 找到main函数中CSS部分并替换
start_marker = "# 强制禁用暗色模式的JavaScript和CSS"
end_marker = '""", unsafe_allow_html=True)'

# 使用正则表达式找到整个CSS块并替换
pattern = r'# 强制禁用暗色模式的JavaScript和CSS.*?""", unsafe_allow_html=True\)'
new_content = re.sub(pattern, new_css_section, content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("CSS和JavaScript样式已更新，包含侧边栏菜单颜色修复")