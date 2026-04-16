#!/usr/bin/env python3
"""优化知识图谱界面和功能"""

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 优化知识图谱界面的CSS样式
css_pattern = r'(\.alert \{.*?\}.*?)(</style>)'
def update_css(match):
    css_content = match.group(1)
    additional_styles = """
/* 知识图谱组件 */
.kg-entity-card {
    background-color: var(--card);
    color: var(--card-foreground);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1rem;
    margin: 0.5rem 0;
    box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1);
}

.kg-relation-card {
    background-color: var(--secondary);
    color: var(--secondary-foreground);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1rem;
    margin: 0.5rem 0;
    box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1);
}

.kg-form-container {
    background-color: var(--popover);
    color: var(--popover-foreground);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1.5rem;
    margin: 1rem 0;
}

.btn-kg {
    background-color: var(--primary) !important;
    color: var(--primary-foreground) !important;
    border: 1px solid var(--primary) !important;
    border-radius: calc(var(--radius) - 2px) !important;
    padding: 0.5rem 1rem !important;
    font-size: 0.875rem !important;
    font-weight: 500 !important;
    cursor: pointer !important;
    margin: 0.25rem !important;
}

.btn-kg-secondary {
    background-color: var(--secondary) !important;
    color: var(--secondary-foreground) !important;
    border: 1px solid var(--border) !important;
}

.btn-kg-danger {
    background-color: var(--destructive) !important;
    color: var(--destructive-foreground) !important;
    border: 1px solid var(--destructive) !important;
}

.kg-search-box {
    background-color: var(--card) !important;
    color: var(--card-foreground) !important;
    border: 1px solid var(--input) !important;
    border-radius: calc(var(--radius) - 2px) !important;
    padding: 0.5rem 1rem !important;
    width: 100% !important;
}

/* 为知识图谱标签添加样式 */
.kg-tag {
    display: inline-block;
    background-color: var(--secondary);
    color: var(--secondary-foreground);
    border: 1px solid var(--border);
    border-radius: 9999px;
    padding: 0.25rem 0.75rem;
    font-size: 0.75rem;
    margin: 0.25rem;
}

/* 优化表格样式 */
.stDataFrame, table {
    background-color: var(--card) !important;
    color: var(--card-foreground) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
}

th {
    background-color: var(--accent) !important;
    color: var(--accent-foreground) !important;
}
"""
    return css_content + additional_styles + match.group(2)

# 更新CSS
updated_content = re.sub(css_pattern, update_css, content, flags=re.DOTALL)

# 优化知识图谱部分的界面代码
kg_section_pattern = r'(with tab1:.*?)(\n\s+with tab2:)'
def optimize_kg_management(match):
    tab1_content = match.group(1)

    # 替换知识图谱管理界面，增加搜索和过滤功能
    new_tab1_content = '''        with tab1:
            # 知识图谱展示区
            st.markdown('<div class="card">', unsafe_allow_html=True)

            col1, col2, col3 = st.columns([2, 1, 1])

            with col1:
                st.markdown("### 📋 知识图谱概览")
                # 添加搜索框
                kg_search = st.text_input("🔍 搜索实体或关系", placeholder="输入关键词搜索...")

            with col2:
                refresh_btn = st.button("🔄 刷新知识图谱", use_container_width=True)

            with col3:
                # 模板下载
                template_kg_data = get_kg_template_data()
                template_kg_df = pd.DataFrame(template_kg_data)
                excel_kg_data = to_excel(template_kg_df)
                st.download_button(
                    label="📄 下载模板",
                    data=excel_kg_data,
                    file_name="知识图谱导入模板.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )

            st.markdown('</div>', unsafe_allow_html=True)

            # 显示知识图谱信息
            st.markdown('<div class="card">', unsafe_allow_html=True)

            kg = load_knowledge_graph()
            if kg and \'entities\' in kg and \'relations\' in kg:
                entity_count = len(kg[\'entities\'])
                relation_count = len(kg[\'relations\'])

                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"""
                    <div class="metric-card">
                        <div class="metric-value">{entity_count}</div>
                        <div class="metric-label">实体总数</div>
                    </div>
                    """, unsafe_allow_html=True)
                with col2:
                    st.markdown(f"""
                    <div class="metric-card">
                        <div class="metric-value">{relation_count}</div>
                        <div class="metric-label">关系总数</div>
                    </div>
                    """, unsafe_allow_html=True)

                if entity_count > 0:
                    # 准备用于搜索的数据
                    filtered_entities = []
                    for ent_id, ent_data in kg[\'entities\'].items():
                        # 如果搜索关键词为空或在实体名称、ID、类型中找到，就包括这个实体
                        if not kg_search or kg_search.lower() in ent_id.lower() or kg_search.lower() in ent_data.get(\'name\', \'\').lower() or kg_search.lower() in ent_data.get(\'type\', \'\').lower():
                            filtered_entities.append({
                                \'实体ID\': ent_id,
                                \'实体名称\': ent_data.get(\'name\', \'\'),
                                \'实体类型\': ent_data.get(\'type\', \'\'),
                                \'属性数量\': len(ent_data.get(\'attributes\', {}))
                            })

                    # 展示实体列表
                    st.markdown("#### 实体列表")
                    if filtered_entities:
                        entities_df = pd.DataFrame(filtered_entities)
                        st.dataframe(entities_df, use_container_width=True, height=300)

                        # 添加实体操作按钮
                        st.markdown("#### 实体操作")
                        col1, col2 = st.columns(2)
                        with col1:
                            if st.button("📊 导出全部实体", type="secondary", use_container_width=True):
                                export_df = pd.DataFrame([
                                    {
                                        \'实体ID\': ent_id,
                                        \'实体名称\': ent_data.get(\'name\', \'\'),
                                        \'实体类型\': ent_data.get(\'type\', \'\'),
                                        \'属性\': json.dumps(ent_data.get(\'attributes\', {}), ensure_ascii=False)
                                    }
                                    for ent_id, ent_data in kg[\'entities\'].items()
                                ])
                                export_data = to_excel(export_df)
                                st.download_button(
                                    label="📥 下载实体数据",
                                    data=export_data,
                                    file_name="知识图谱实体导出.xlsx",
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                    use_container_width=True
                                )

                        with col2:
                            entity_types = list(set([ent_data.get(\'type\', \'未知\') for ent_data in kg[\'entities\'].values()]))
                            if len(entity_types) > 1:
                                selected_type = st.selectbox("筛选实体类型", [\'全部\'] + entity_types)
                                if selected_type != \'全部\':
                                    filtered_by_type = [item for item in filtered_entities if item[\'实体类型\'] == selected_type]
                                    st.write(f"显示 {len(filtered_by_type)} 个{selected_type}类型的实体")
                    else:
                        st.info("没有找到匹配的实体")

                    # 展示关系列表
                    if relation_count > 0:
                        # 准备用于搜索的关系数据
                        filtered_relations = []
                        for rel in kg[\'relations\']:
                            # 如果搜索关键词为空或在关系类型中找到，就包括这个关系
                            if not kg_search or kg_search.lower() in rel.get(\'type\', \'\').lower():
                                from_name = kg[\'entities\'].get(rel[\'from\'], {}).get(\'name\', rel[\'from\'])
                                to_name = kg[\'entities\'].get(rel[\'to\'], {}).get(\'name\', rel[\'to\'])

                                filtered_relations.append({
                                    \'起始实体\': f"{rel[\'from\']} - {from_name}",
                                    \'关系类型\': rel[\'type\'],
                                    \'目标实体\': f"{rel[\'to\']} - {to_name}",
                                    \'关系强度\': rel[\'strength\']
                                })

                        st.markdown("#### 关系列表")
                        if filtered_relations:
                            relations_df = pd.DataFrame(filtered_relations)
                            st.dataframe(relations_df, use_container_width=True, height=300)
                        else:
                            st.info("没有找到匹配的关系")
                else:
                    st.info("知识图谱中暂无实体数据")
            else:
                st.info("当前没有加载的知识图谱数据")

            st.markdown('</div>', unsafe_allow_html=True)
'''
    return new_tab1_content + match.group(2)

# 更新知识图谱管理界面
updated_content = re.sub(kg_section_pattern, optimize_kg_management, updated_content, flags=re.DOTALL)

# 更新知识图谱编辑界面，使其更现代化
edit_section_pattern = r'(with tab3:.*?)(\n\s+with st\.form\("add_entity_form"\):)'
original_content = r'(with tab3:.*?)(\n\s+st\.markdown\("</div>", unsafe_allow_html=True\))'

def optimize_kg_edit(match):
    tab3_content = match.group(1)

    # 替换知识图谱编辑界面，使其更现代化
    new_tab3_content = '''        with tab3:
            # 手动编辑区
            st.markdown('<div class="kg-form-container">', unsafe_allow_html=True)

            st.markdown("### ✏️ 手动编辑知识图谱")
            st.info("在此处您可以直接添加、修改或删除知识图谱中的实体和关系")

            kg = load_knowledge_graph()
'''

    return new_tab3_content + match.group(2)

# 应用更改
updated_content = re.sub(original_content, optimize_kg_edit, updated_content, flags=re.DOTALL)

# 写回文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
    f.write(updated_content)

print("知识图谱界面和功能已优化完成")