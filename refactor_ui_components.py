#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 改进CSS样式，使界面更现代化和协调
updated_css = '''    # 强制应用完全控制的浅色主题
    st.markdown("""
    <style>
    /* 全局样式重置 */
    *, *::before, *::after {
        box-sizing: border-box;
    }

    /* 基础样式 */
    html, body, .stApp, .main {
        background-color: #f8fafc !important;
        color: #1e293b !important;
    }

    /* 侧边栏样式 - 更好的视觉层次 */
    [data-testid="stSidebar"] {
        background: linear-gradient(135deg, #f1f5f9 0%, #e2e8f0 100%) !important;
        border-right: 1px solid #e2e8f0 !important;
    }

    [data-testid="stSidebar"] * {
        color: #1e293b !important;
        background-color: transparent !important;
    }

    /* 模块标题样式 */
    .module-header {
        background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%);
        color: white;
        padding: 15px 20px;
        border-radius: 8px;
        margin-bottom: 20px;
        font-size: 1.5em;
        font-weight: bold;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }

    /* 仪表盘指标样式 */
    .dashboard-metric {
        background: white;
        padding: 20px;
        border-radius: 10px;
        text-align: center;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
        border: 1px solid #e2e8f0;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }

    .dashboard-metric:hover {
        transform: translateY(-3px);
        box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
    }

    .metric-value {
        font-size: 2em;
        font-weight: bold;
        color: #3b82f6;
        margin-bottom: 5px;
    }

    .metric-label {
        font-size: 0.9em;
        color: #64748b;
    }

    /* 卡片样式 */
    .module-card, .filter-section, .results-section {
        background: white;
        border-radius: 12px;
        padding: 25px;
        margin: 15px 0;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05);
        border: 1px solid #e2e8f0;
    }

    /* 顶部状态栏 */
    .top-status-bar {
        background: white;
        padding: 15px 25px;
        border-radius: 8px;
        margin-bottom: 20px;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
        border: 1px solid #e2e8f0;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }

    .main-title {
        font-size: 1.4em;
        font-weight: bold;
        color: #1e293b;
    }

    .breadcrumb {
        margin-top: 5px;
    }

    .breadcrumb-item {
        color: #64748b;
        font-size: 0.9em;
    }

    .breadcrumb-separator {
        margin: 0 8px;
        color: #cbd5e1;
    }

    /* 按钮样式 */
    .stButton > button {
        color: #3b82f6 !important;
        background-color: white !important;
        border: 2px solid #3b82f6 !important;
        border-radius: 8px !important;
        padding: 0.5rem 1rem !important;
        font-weight: 500 !important;
        transition: all 0.2s ease !important;
    }

    .stButton > button:hover {
        color: white !important;
        background-color: #3b82f6 !important;
        box-shadow: 0 4px 6px rgba(59, 130, 246, 0.2) !important;
    }

    .stButton > button:active {
        transform: translateY(1px) !important;
    }

    /* 输入框样式 */
    .stTextInput input, .stTextArea textarea, .stSelectbox input {
        background-color: white !important;
        color: #1e293b !important;
        border: 1px solid #cbd5e1 !important;
        border-radius: 8px !important;
        padding: 0.5rem !important;
    }

    /* 信息提示框 */
    .stInfo, .stSuccess, .stWarning, .stError, [data-testid="stTooltip"] {
        background-color: white !important;
        border: 1px solid #e2e8f0 !important;
        border-left: 4px solid #3b82f6 !important;
        color: #1e293b !important;
        border-radius: 0 8px 8px 0 !important;
    }

    /* 数据表格 */
    table, [data-testid="stDataFrame"], [data-testid="stTable"] {
        background-color: white !important;
        color: #1e293b !important;
        border-radius: 8px !important;
        overflow: hidden !important;
    }

    /* 标题样式 */
    h1, h2, h3, h4, h5, h6, .stMarkdown, [data-testid="stText"] {
        color: #1e293b !important;
    }

    /* 特殊组件 */
    [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stAppViewContainer"] {
        background-color: #f8fafc !important;
        color: #1e293b !important;
    }

    /* 过滤器重置 */
    *, *::before, *::after {
        -webkit-filter: none !important;
        filter: none !important;
        backdrop-filter: none !important;
    }

    /* Radio按钮样式 */
    [data-testid="stRadio"] label {
        color: #1e293b !important;
    }

    [data-testid="stRadio"] input[type="radio"] + label {
        color: #1e293b !important;
    }

    /* 侧边栏特定元素样式 */
    [data-testid="stSidebar"] [data-testid="stSelectbox"],
    [data-testid="stSidebar"] [data-testid="stRadio"],
    [data-testid="stSidebar"] [data-testid="stCheckbox"],
    [data-testid="stSidebar"] [data-testid="stSlider"] {
        color: #1e293b !important;
    }

    /* SVG图标 */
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
            sidebar.style.setProperty('background', 'linear-gradient(135deg, #f1f5f9 0%, #e2e8f0 100%)', 'important');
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

# 替换CSS部分
pattern = r'# 强制应用完全控制的浅色主题.*?\), unsafe_allow_html=True\)'
new_content = re.sub(pattern, updated_css, content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("UI组件已重构，使用了更现代化的样式设计")