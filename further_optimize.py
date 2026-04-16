#!/usr/bin/env python3
"""进一步优化界面和功能"""

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 添加一些缺失的CSS样式以增强整体UI
css_additions = """
/* 为提示信息添加更明显的样式 */
.stAlert {
    border-radius: var(--radius) !important;
    border: 1px solid var(--border) !important;
    padding: 1rem !important;
    margin: 1rem 0 !important;
}

.success-message {
    background-color: #d4edda !important;
    color: #155724 !important;
    border: 1px solid #c3e6cb !important;
    border-radius: var(--radius) !important;
    padding: 1rem !important;
}

.warning-message {
    background-color: #fff3cd !important;
    color: #856404 !important;
    border: 1px solid #ffeaa7 !important;
    border-radius: var(--radius) !important;
    padding: 1rem !important;
}

.error-message {
    background-color: #f8d7da !important;
    color: #721c24 !important;
    border: 1px solid #f5c6cb !important;
    border-radius: var(--radius) !important;
    padding: 1rem !important;
}

/* 进度条样式优化 */
.stProgress > div > div {
    background-color: var(--primary) !important;
}

/* 按钮悬停效果 */
.btn-primary:hover, .btn-kg:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06) !important;
}

/* 优化侧边栏导航项目 */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] ul {
    padding-left: 0.5rem;
}

.sidebar-nav-item {
    padding: 0.5rem;
    border-radius: calc(var(--radius) - 4px);
    margin: 0.25rem 0;
    transition: all 0.2s ease;
}

.sidebar-nav-item:hover {
    background-color: var(--accent);
}

/* 优化数据表格 */
.stDataFrame {
    border-radius: var(--radius) !important;
}

table {
    border-collapse: collapse;
    border-radius: var(--radius) !important;
    overflow: hidden;
}

th, td {
    padding: 0.75rem !important;
    text-align: left !important;
}

/* 滚动条样式 */
::-webkit-scrollbar {
    width: 8px;
    height: 8px;
}

::-webkit-scrollbar-track {
    background: var(--secondary);
    border-radius: 4px;
}

::-webkit-scrollbar-thumb {
    background: var(--muted-foreground);
    border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
    background: var(--foreground);
}
"""

# 插入CSS到样式块中
pattern = r'(</style>)'
updated_content = re.sub(pattern, css_additions + r'\1', content)

# 添加一个功能：在首页添加快速分析功能
overview_pattern = r'(with col3:.*?)(\n\s+with col1:.*?首页概览.*?\n)'
def add_quick_analysis(match):
    first_col = match.group(1)  # col3部分（节约成本估算）

    # 添加新的col4用于快速分析
    quick_analysis_col = '''
        with col4:
            st.markdown("""
            <div class="metric-card" style="cursor: pointer;" onclick="window.parent.postMessage({action: 'navigate', page: 'comparison'}, '*')">
                <div class="metric-value">⚡</div>
                <div class="metric-label">快速分析</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")

        # 添加最近分析记录
        st.markdown('<div class="header">📝 最近分析记录</div>', unsafe_allow_html=True)

        # 这里可以添加最近分析的模拟数据显示
        recent_analyses = [
            {"时间": "今天 14:30", "物料对数": 156, "相似度≥0.7": 12},
            {"时间": "今天 10:15", "物料对数": 89, "相似度≥0.7": 5},
            {"时间": "昨天 16:45", "物料对数": 203, "相似度≥0.7": 18}
        ]
        recent_df = pd.DataFrame(recent_analyses)
        st.dataframe(recent_df, use_container_width=True)

        # 添加到原始匹配内容
'''

    return first_col + quick_analysis_col + match.group(2)

# 更新首页内容
updated_content = re.sub(overview_pattern, add_quick_analysis, updated_content, count=1)

# 再次写入文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(updated_content)

print("界面和功能进一步优化完成")