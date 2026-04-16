#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 创建一个最简单、最直接的CSS样式，优先级最高
ultimate_fix_css = '''# Ultimate visibility fix
st.markdown("""
<style>
/* Ultimate reset to ensure visibility */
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
    background: #f8fafc !important;
    color: #1e293b !important;
}

/* Override any theme */
.stApp {
    background: #f8fafc !important;
    color: #1e293b !important;
}

/* Specific element overrides */
[data-testid="stSidebar"] {
    background: #f1f5f9 !important;
    color: #1e293b !important;
}

/* Force all text elements to be visible */
*, *:before, *:after {
    background: #f8fafc !important;
    color: #1e293b !important;
    border-color: #cbd5e1 !important;
}

/* Remove all filters that might affect visibility */
*, *:before, *:after {
    -webkit-filter: none !important;
    filter: none !important;
    backdrop-filter: none !important;
}

/* Ensure content containers have proper background */
.main, .block-container {
    background: #f8fafc !important;
    color: #1e293b !important;
}

/* Specific UI components */
.module-card, .filter-section, .results-section {
    background: white !important;
    color: #1e293b !important;
    border: 1px solid #e2e8f0 !important;
}

/* Buttons */
.stButton > button {
    background: white !important;
    color: #3b82f6 !important;
    border: 1px solid #3b82f6 !important;
}

.stButton > button:hover {
    background: #3b82f6 !important;
    color: white !important;
}

/* Inputs */
.stTextInput input, .stTextArea textarea, .stSelectbox input {
    background: white !important;
    color: #1e293b !important;
    border: 1px solid #cbd5e1 !important;
}

/* Alerts */
.stInfo, .stSuccess, .stWarning, .stError {
    background: white !important;
    color: #1e293b !important;
    border: 1px solid #e2e8f0 !important;
}

/* Tables */
table, [data-testid="stDataFrame"] {
    background: white !important;
    color: #1e293b !important;
}

/* Headers */
.module-header {
    background: #3b82f6 !important;
    color: white !important;
}

/* Top bar */
.top-status-bar {
    background: white !important;
    color: #1e293b !important;
    border: 1px solid #e2e8f0 !important;
}

/* Sidebar items */
[data-testid="stSidebar"] * {
    background: transparent !important;
    color: #1e293b !important;
}

/* Radio buttons */
[data-testid="stRadio"] label {
    color: #1e293b !important;
}
</style>
<script>
// JavaScript to enforce visibility
document.addEventListener('DOMContentLoaded', function() {
    // Force background and text colors on document element
    document.documentElement.style.setProperty('--bg', '#f8fafc');

    // Apply to body
    document.body.style.backgroundColor = '#f8fafc';
    document.body.style.color = '#1e293b';

    // Walk through all elements to force colors
    const walker = document.createTreeWalker(
        document.body,
        NodeFilter.SHOW_ELEMENT,
        null,
        false
    );

    let node;
    while (node = walker.nextNode()) {
        if (node.tagName !== 'STYLE' && node.tagName !== 'SCRIPT' && node.tagName !== 'LINK') {
            node.style.setProperty('background', '#f8fafc', 'important');
            node.style.setProperty('backgroundColor', '#f8fafc', 'important');
            node.style.setProperty('color', '#1e293b', 'important');
        }
    }
});

// Additional enforcement after all resources are loaded
window.addEventListener('load', function() {
    setTimeout(() => {
        document.body.style.setProperty('background', '#f8fafc', 'important');
        document.body.style.setProperty('color', '#1e293b', 'important');

        // Re-apply to sidebar specifically
        const sidebar = document.querySelector('[data-testid="stSidebar"]');
        if (sidebar) {
            sidebar.style.setProperty('background', '#f1f5f9', 'important');
            sidebar.style.setProperty('color', '#1e293b', 'important');
        }
    }, 500);
});
</script>
""", unsafe_allow_html=True)

# 设置页面配置 - 采用宽屏模式以便更好地展示内容
st.set_page_config(
    page_title="北元化工物料相似度对比平台",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded"
)
'''

# 替换整个页面配置部分
pattern = r'# 强制应用.*?initial_sidebar_state="expanded"\s*\n\)'
new_content = re.sub(pattern, ultimate_fix_css, content, flags=re.DOTALL)

# 再移除main函数中的CSS部分，因为已经在顶部应用了
main_css_pattern = r'# 强制应用现代化浅色主题.*?unsafe_allow_html=True\)'
new_content = re.sub(main_css_pattern, '', new_content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("已完成终极修复，应用了最高优先级的样式确保可见性")