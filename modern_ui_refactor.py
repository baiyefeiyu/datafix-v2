#!/usr/bin/env python3

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义现代化的CSS样式，类似于shadcn/ui风格
modern_css = '''    # 强制应用现代化浅色主题
    st.markdown("""
    <style>
    /* Tailwind-inspired base styles */
    :root {
        --background: #f8fafc;
        --foreground: #1e293b;
        --card: #ffffff;
        --card-foreground: #1e293b;
        --popover: #ffffff;
        --popover-foreground: #1e293b;
        --primary: #3b82f6;
        --primary-foreground: #f8fafc;
        --secondary: #f1f5f9;
        --secondary-foreground: #1e293b;
        --muted: #f1f5f9;
        --muted-foreground: #64748b;
        --accent: #e2e8f0;
        --accent-foreground: #1e293b;
        --destructive: #ef4444;
        --destructive-foreground: #f8fafc;
        --border: #e2e8f0;
        --input: #cbd5e1;
        --ring: #3b82f6;
        --radius: 0.5rem;
    }

    /* Global styles */
    * {
        border-color: var(--border);
    }

    body {
        background-color: var(--background);
        color: var(--foreground);
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif;
    }

    /* Container styles */
    .stApp, .main {
        background-color: var(--background);
        color: var(--foreground);
    }

    /* Card component (similar to shadcn/ui) */
    .module-card, .filter-section, .results-section {
        background-color: var(--card);
        color: var(--card-foreground);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.5rem;
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1);
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: var(--secondary);
        color: var(--secondary-foreground);
        border-right: 1px solid var(--border);
    }

    [data-testid="stSidebar"] * {
        color: var(--secondary-foreground) !important;
    }

    /* Header/Module titles */
    .module-header {
        background-color: var(--primary);
        color: var(--primary-foreground);
        padding: 1rem 1.5rem;
        border-radius: var(--radius);
        margin-bottom: 1.5rem;
        font-size: 1.5rem;
        font-weight: 600;
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1);
    }

    /* Dashboard metrics */
    .dashboard-metric {
        background-color: var(--card);
        color: var(--card-foreground);
        border: 1px solid var(--border);
        border-radius: var(--radius);
        padding: 1.5rem;
        text-align: center;
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1);
        transition: box-shadow 0.15s ease;
    }

    .dashboard-metric:hover {
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -2px rgba(0, 0, 0, 0.1);
    }

    .metric-value {
        font-size: 2rem;
        font-weight: 700;
        color: var(--primary);
        margin-bottom: 0.25rem;
    }

    .metric-label {
        font-size: 0.875rem;
        color: var(--muted-foreground);
    }

    /* Top status bar */
    .top-status-bar {
        background-color: var(--card);
        color: var(--card-foreground);
        padding: 1rem 1.5rem;
        border-radius: var(--radius);
        margin-bottom: 1.5rem;
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1);
        display: flex;
        justify-content: space-between;
        align-items: center;
    }

    .main-title {
        font-size: 1.25rem;
        font-weight: 600;
        color: var(--foreground);
    }

    .breadcrumb {
        margin-top: 0.25rem;
    }

    .breadcrumb-item {
        color: var(--muted-foreground);
        font-size: 0.875rem;
    }

    .breadcrumb-separator {
        margin: 0 0.5rem;
        color: var(--input);
    }

    /* Button component (similar to shadcn/ui) */
    .stButton > button {
        background-color: var(--primary) !important;
        color: var(--primary-foreground) !important;
        border: 1px solid var(--primary) !important;
        border-radius: calc(var(--radius) - 2px) !important;
        padding: 0.5rem 1rem !important;
        font-size: 0.875rem !important;
        font-weight: 500 !important;
        transition-property: color, background-color, border-color, text-decoration-color, fill, stroke, box-shadow !important;
        transition-timing-function: cubic-bezier(0.4, 0, 0.2, 1) !important;
        transition-duration: 200ms !important;
        cursor: pointer !important;
    }

    .stButton > button:hover {
        background-color: #2563eb !important; /* Primary hover */
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -2px rgba(0, 0, 0, 0.1) !important;
    }

    .stButton > button:active {
        transform: scale(0.98) !important;
    }

    .stButton > button.secondary {
        background-color: var(--secondary) !important;
        color: var(--secondary-foreground) !important;
        border: 1px solid var(--border) !important;
    }

    .stButton > button.secondary:hover {
        background-color: #e2e8f0 !important; /* Secondary hover */
    }

    /* Input components */
    .stTextInput input, .stTextArea textarea, .stSelectbox input {
        background-color: var(--card) !important;
        color: var(--card-foreground) !important;
        border: 1px solid var(--input) !important;
        border-radius: calc(var(--radius) - 2px) !important;
        padding: 0.5rem !important;
    }

    .stTextInput input:focus, .stTextArea textarea:focus, .stSelectbox input:focus {
        outline: 2px solid var(--ring) !important;
        outline-offset: 2px !important;
    }

    /* Alert components */
    .stInfo, .stSuccess, .stWarning, .stError {
        background-color: var(--card) !important;
        color: var(--card-foreground) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius) !important;
        padding: 0.75rem 1rem !important;
    }

    /* Data frames and tables */
    table, [data-testid="stDataFrame"], [data-testid="stTable"] {
        background-color: var(--card) !important;
        color: var(--card-foreground) !important;
        border-radius: calc(var(--radius) - 2px) !important;
        border: 1px solid var(--border) !important;
    }

    /* Headers and text */
    h1, h2, h3, h4, h5, h6, .stMarkdown, [data-testid="stText"] {
        color: var(--foreground) !important;
    }

    /* Special components */
    [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stAppViewContainer"] {
        background-color: var(--background) !important;
        color: var(--foreground) !important;
    }

    /* Remove filters */
    *, *::before, *::after {
        -webkit-filter: none !important;
        filter: none !important;
        backdrop-filter: none !important;
    }

    /* Radio buttons */
    [data-testid="stRadio"] label {
        color: var(--foreground) !important;
    }

    [data-testid="stRadio"] input[type="radio"] + label {
        color: var(--foreground) !important;
    }

    /* Sidebar elements */
    [data-testid="stSidebar"] [data-testid="stSelectbox"],
    [data-testid="stSidebar"] [data-testid="stRadio"],
    [data-testid="stSidebar"] [data-testid="stCheckbox"],
    [data-testid="stSidebar"] [data-testid="stSlider"] {
        color: var(--secondary-foreground) !important;
    }

    /* SVG icons */
    svg, [data-testid="stSidebar"] svg {
        fill: var(--foreground) !important;
    }

    /* Scrollbars */
    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }

    ::-webkit-scrollbar-track {
        background: var(--muted);
        border-radius: 4px;
    }

    ::-webkit-scrollbar-thumb {
        background: var(--accent);
        border-radius: 4px;
    }

    ::-webkit-scrollbar-thumb:hover {
        background: var(--muted-foreground);
    }
    </style>
    <script>
    // Apply theme via JavaScript as backup
    document.addEventListener('DOMContentLoaded', function() {
        // Ensure theme is applied
        document.body.style.backgroundColor = 'var(--background, #f8fafc)';
        document.body.style.color = 'var(--foreground, #1e293b)';

        // Reapply theme to prevent dark mode override
        const style = document.createElement('style');
        style.textContent = `
            html, body, .stApp, .main {
                background-color: var(--background, #f8fafc) !important;
                color: var(--foreground, #1e293b) !important;
            }

            [data-testid="stSidebar"] {
                background-color: var(--secondary, #f1f5f9) !important;
            }
        `;
        document.head.appendChild(style);

        // Watch for dynamic elements and apply theme
        const observer = new MutationObserver(function(mutations) {
            mutations.forEach(function(mutation) {
                mutation.addedNodes.forEach(function(node) {
                    if (node.nodeType === 1) { // Element node
                        node.style.setProperty('background-color', 'var(--background, #f8fafc)', 'important');
                        node.style.setProperty('color', 'var(--foreground, #1e293b)', 'important');
                    }
                });
            });
        });

        observer.observe(document.body, {
            childList: true,
            subtree: true
        });
    });

    // Additional theme enforcement on load
    window.addEventListener('load', function() {
        setTimeout(() => {
            document.body.style.backgroundColor = 'var(--background, #f8fafc)';
            document.body.style.color = 'var(--foreground, #1e293b)';
        }, 100);
    });
    </script>
    """, unsafe_allow_html=True)'''

# 替换CSS部分
pattern = r'# 强制应用现代化浅色主题.*?\), unsafe_allow_html=True\)'
new_content = re.sub(pattern, modern_css, content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("界面已重构为现代化风格，使用了类似shadcn/ui的设计语言")