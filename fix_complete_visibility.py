#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义全新的、最全面的CSS样式部分，确保所有元素都有合适的背景色和文字颜色
complete_css_section = '''    # 强制应用完全控制的浅色主题
    st.markdown("""
    <style>
    /* 最强制的全局样式重置 - 确保不会出现黑屏或白屏 */
    html, body, div, span, applet, object, iframe,
    h1, h2, h3, h4, h5, h6, p, blockquote, pre,
    a, abbr, acronym, address, big, cite, code,
    del, dfn, em, img, ins, kbd, q, s, samp,
    small, strike, strong, sub, sup, tt, var,
    b, u, i, center,
    dl, dt, dd, ol, ul, li,
    fieldset, form, label, legend,
    table, caption, tbody, tfoot, thead, tr, th, td,
    article, aside, canvas, details, embed,
    figure, figcaption, footer, header, hgroup,
    menu, nav, output, ruby, section, summary,
    time, mark, audio, video {
        background-color: #f8fafc !important;
        color: #1e293b !important;
        border-color: #cbd5e1 !important;
    }

    /* 确保所有容器都是浅色背景 */
    .stApp, .main, .block-container {
        background-color: #f8fafc !important;
    }

    /* 强制覆盖可能的暗色模式 */
    [data-theme-default="dark"], [data-theme="dark"], [data-theme="light"] {
        background-color: #f8fafc !important;
        color: #1e293b !important;
    }

    /* 确保所有Streamlit特定组件都有正确样式 */
    [data-testid="stSidebar"] {
        background-color: #f1f5f9 !important;
    }

    [data-testid="stSidebar"] * {
        color: #1e293b !important;
        background-color: transparent !important;
    }

    /* 确保按钮有适当的颜色 */
    .stButton > button {
        color: #3b82f6 !important;
        background-color: #ffffff !important;
        border: 1px solid #3b82f6 !important;
    }

    .stButton > button:hover {
        color: #ffffff !important;
        background-color: #3b82f6 !important;
    }

    /* 确保输入框有适当的样式 */
    .stTextInput input, .stTextArea textarea, .stSelectbox input {
        background-color: #ffffff !important;
        color: #1e293b !important;
        border: 1px solid #cbd5e1 !important;
    }

    /* 确保信息提示框可见 */
    .stInfo, .stSuccess, .stWarning, .stError, [data-testid="stTooltip"] {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        color: #1e293b !important;
    }

    /* 确保所有表格和数据框可见 */
    table, [data-testid="stDataFrame"], [data-testid="stTable"] {
        background-color: #ffffff !important;
        color: #1e293b !important;
    }

    /* 确保标题和标签可见 */
    h1, h2, h3, h4, h5, h6, .stMarkdown, [data-testid="stText"], .css-1v0mbdj {
        color: #1e293b !important;
    }

    /* 针对特殊组件的样式 */
    [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stAppViewContainer"] {
        background-color: #f8fafc !important;
        color: #1e293b !important;
    }

    /* 移除所有过滤器效果 */
    *, *::before, *::after {
        -webkit-filter: none !important;
        filter: none !important;
        backdrop-filter: none !important;
    }

    /* 特定的模块卡片样式 */
    .module-card, .filter-section, .results-section {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        color: #1e293b !important;
    }

    /* 侧边栏特定元素样式 */
    [data-testid="stSidebar"] [data-testid="stSelectbox"],
    [data-testid="stSidebar"] [data-testid="stRadio"],
    [data-testid="stSidebar"] [data-testid="stCheckbox"],
    [data-testid="stSidebar"] [data-testid="stSlider"] {
        color: #1e293b !important;
    }

    /* 确保所有SVG图标可见 */
    svg, [data-testid="stSidebar"] svg {
        fill: #1e293b !important;
    }
    </style>
    <script>
    // JavaScript强制应用样式
    document.addEventListener('DOMContentLoaded', function() {
        // 确保body背景色
        document.body.style.backgroundColor = '#f8fafc';
        document.body.style.color = '#1e293b';

        // 确保html背景色
        document.documentElement.style.backgroundColor = '#f8fafc';
        document.documentElement.style.color = '#1e293b';

        // 遍历所有元素并强制设置样式
        const allElements = document.getElementsByTagName('*');
        for (let i = 0; i < allElements.length; i++) {
            const element = allElements[i];
            if (element.tagName !== 'STYLE' && element.tagName !== 'SCRIPT' && element.tagName !== 'LINK') {
                element.style.setProperty('background-color', '#f8fafc', 'important');
                element.style.setProperty('color', '#1e293b', 'important');
                element.style.setProperty('-webkit-filter', 'none', 'important');
                element.style.setProperty('filter', 'none', 'important');
            }
        }

        // 专门处理侧边栏
        const sidebar = document.querySelector('[data-testid="stSidebar"]');
        if (sidebar) {
            sidebar.style.setProperty('background-color', '#f1f5f9', 'important');
            const sidebarChildren = sidebar.querySelectorAll('*');
            for (let i = 0; i < sidebarChildren.length; i++) {
                sidebarChildren[i].style.setProperty('color', '#1e293b', 'important');
                sidebarChildren[i].style.setProperty('background-color', 'transparent', 'important');
            }
        }
    });

    // 再次确认样式的额外事件监听器
    window.addEventListener('load', function() {
        setTimeout(() => {
            document.body.style.backgroundColor = '#f8fafc';
            document.body.style.color = '#1e293b';
        }, 100);
    });
    </script>
    """, unsafe_allow_html=True)'''

# 找到main函数中CSS部分并替换 - 查找从 # 强制应用完全控制的浅色主题 开始的部分
start_marker = "# 强制应用完全控制的浅色主题"
end_marker = '), unsafe_allow_html=True)'

# 使用正则表达式找到整个CSS块并替换，如果没有找到则在合适位置插入
if start_marker in content:
    # 如果存在旧的CSS部分，进行替换
    pattern = r'# 强制应用完全控制的浅色主题.*?\), unsafe_allow_html=True\)'
    new_content = re.sub(pattern, complete_css_section, content, flags=re.DOTALL)
else:
    # 如果不存在，则在main函数开始处插入
    main_start_pattern = r'(def main\(\):\s*\n.*?)# 设置页面配置'
    new_css_insert = r'\1' + complete_css_section + '\n\n    # 设置页面配置'
    new_content = re.sub(main_start_pattern, new_css_insert, content)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("完成全面的可见性修复，已更新CSS和JavaScript样式以确保所有内容可见")