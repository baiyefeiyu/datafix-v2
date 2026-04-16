#!/usr/bin/env python3
"""修复知识图谱部分的缩进错误 - 精确版本"""

import re

# 读取文件
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义正确的知识图谱管理部分代码
correct_kg_management_code = '''    with tab1:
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
        if kg and 'entities' in kg and 'relations' in kg:
            entity_count = len(kg['entities'])
            relation_count = len(kg['relations'])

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
                for ent_id, ent_data in kg['entities'].items():
                    # 如果搜索关键词为空或在实体名称、ID、类型中找到，就包括这个实体
                    if not kg_search or kg_search.lower() in ent_id.lower() or kg_search.lower() in ent_data.get('name', '').lower() or kg_search.lower() in ent_data.get('type', '').lower():
                        filtered_entities.append({
                            '实体ID': ent_id,
                            '实体名称': ent_data.get('name', ''),
                            '实体类型': ent_data.get('type', ''),
                            '属性数量': len(ent_data.get('attributes', {}))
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
                                    '实体ID': ent_id,
                                    '实体名称': ent_data.get('name', ''),
                                    '实体类型': ent_data.get('type', ''),
                                    '属性': json.dumps(ent_data.get('attributes', {}), ensure_ascii=False)
                                }
                                for ent_id, ent_data in kg['entities'].items()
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
                        entity_types = list(set([ent_data.get('type', '未知') for ent_data in kg['entities'].values()]))
                        if len(entity_types) > 1:
                            selected_type = st.selectbox("筛选实体类型", ['全部'] + entity_types)
                            if selected_type != '全部':
                                filtered_by_type = [item for item in filtered_entities if item['实体类型'] == selected_type]
                                st.write(f"显示 {len(filtered_by_type)} 个{selected_type}类型的实体")
                else:
                    st.info("没有找到匹配的实体")

                # 展示关系列表
                if relation_count > 0:
                    # 准备用于搜索的关系数据
                    filtered_relations = []
                    for rel in kg['relations']:
                        # 如果搜索关键词为空或在关系类型中找到，就包括这个关系
                        if not kg_search or kg_search.lower() in rel.get('type', '').lower():
                            from_name = kg['entities'].get(rel['from'], {}).get('name', rel['from'])
                            to_name = kg['entities'].get(rel['to'], {}).get('name', rel['to'])

                            filtered_relations.append({
                                '起始实体': f"{rel['from']} - {from_name}",
                                '关系类型': rel['type'],
                                '目标实体': f"{rel['to']} - {to_name}",
                                '关系强度': rel['strength']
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

        st.markdown('</div>', unsafe_allow_html=True)'''

# 找到需要替换的位置
start_marker = '    with tab1:\n        # 知识图谱展示区'
end_marker = '\n    with tab2:'

# 查找开始标记
start_pos = content.find(start_marker)
if start_pos != -1:
    # 查找结束标记，从开始标记之后找
    search_after_start = content[start_pos:]
    end_pos_relative = search_after_start.find(end_marker)

    if end_pos_relative != -1:
        end_pos = start_pos + end_pos_relative

        # 提取开始标记之前的代码
        before_code = content[:start_pos]

        # 提取结束标记之后的代码
        after_code = content[end_pos:]

        # 组合新代码
        updated_content = before_code + correct_kg_management_code + after_code

        # 写回文件
        with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
            f.write(updated_content)

        print("知识图谱管理部分代码已替换并修复缩进")
    else:
        print("未能找到结束标记")
else:
    print("未能找到开始标记")

# 同样修复tab3的内容缩进
with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 定义正确的tab3内容
correct_kg_edit_code = '''    with tab3:
        # 手动编辑区
        st.markdown('<div class="kg-form-container">', unsafe_allow_html=True)

        st.markdown("### ✏️ 手动编辑知识图谱")
        st.info("在此处您可以直接添加、修改或删除知识图谱中的实体和关系")

        kg = load_knowledge_graph()

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("#### 添加实体")

            with st.form("add_entity_form"):
                entity_id = st.text_input("实体ID", placeholder="如: ENT001")
                entity_name = st.text_input("实体名称", placeholder="如: PVC树脂SG-5级")
                entity_type = st.selectbox("实体类型", ["物料", "设备", "配件", "原料", "其他"])
                entity_attrs = st.text_area("实体属性(JSON格式)", placeholder='{"规格": "SG-5", "用途": "工业"}', height=100)

                if st.form_submit_button("➕ 添加实体"):
                    if entity_id and entity_name:
                        try:
                            import json
                            attrs_dict = json.loads(entity_attrs) if entity_attrs else {}

                            if 'entities' not in kg:
                                kg['entities'] = {}

                            kg['entities'][entity_id] = {
                                'name': entity_name,
                                'type': entity_type,
                                'attributes': attrs_dict
                            }

                            save_knowledge_graph(kg)
                            st.success(f"✅ 实体 '{entity_name}' 已添加")
                        except json.JSONDecodeError:
                            st.error("❌ 属性格式不正确，请使用有效的JSON格式")
                    else:
                        st.error("❌ 请填写实体ID和实体名称")

        with col2:
            st.markdown("#### 添加关系")

            if 'entities' in kg and kg['entities']:
                entity_ids = list(kg['entities'].keys())

                with st.form("add_relation_form"):
                    from_ent = st.selectbox("起始实体", entity_ids, format_func=lambda x: f"{x} - {kg['entities'][x]['name']}")
                    relation_type = st.text_input("关系类型", placeholder="如: 同类物料")
                    to_ent = st.selectbox("目标实体", entity_ids, format_func=lambda x: f"{x} - {kg['entities'][x]['name']}")
                    strength = st.slider("关系强度", 0.0, 1.0, 0.5)

                    if st.form_submit_button("🔗 添加关系"):
                        if 'relations' not in kg:
                            kg['relations'] = []

                        new_relation = {
                            'from': from_ent,
                            'to': to_ent,
                            'type': relation_type,
                            'strength': strength
                        }

                        kg['relations'].append(new_relation)
                        save_knowledge_graph(kg)
                        st.success(f"✅ 关系 '{relation_type}' 已添加")
            else:
                st.info("请先添加实体")

        st.markdown('</div>', unsafe_allow_html=True)

        # 删除功能
        st.markdown('<div class="card">', unsafe_allow_html=True)

        st.markdown("#### 🗑️ 删除操作")

        if 'entities' in kg and kg['entities']:
            col1, col2 = st.columns(2)

            with col1:
                entity_to_delete = st.selectbox("选择要删除的实体", list(kg['entities'].keys()), format_func=lambda x: f"{x} - {kg['entities'][x]['name']}")
                if st.button("🗑️ 删除实体", type="secondary"):
                    # 删除实体及其相关关系
                    del kg['entities'][entity_to_delete]

                    # 也要删除涉及该实体的关系
                    kg['relations'] = [rel for rel in kg['relations']
                                      if rel['from'] != entity_to_delete and rel['to'] != entity_to_delete]

                    save_knowledge_graph(kg)
                    st.success(f"✅ 实体 '{entity_to_delete}' 及其关系已删除")

            with col2:
                if 'relations' in kg and kg['relations']:
                    # 为每个关系生成显示文本
                    relation_options = []
                    for i, rel in enumerate(kg['relations']):
                        from_name = kg['entities'].get(rel['from'], {}).get('name', rel['from'])
                        to_name = kg['entities'].get(rel['to'], {}).get('name', rel['to'])
                        relation_desc = f"{from_name} → {rel['type']} → {to_name} (强度: {rel['strength']})"
                        relation_options.append((relation_desc, i))

                    if relation_options:
                        selected_rel_desc, selected_rel_idx = st.selectbox(
                            "选择要删除的关系",
                            relation_options,
                            format_func=lambda x: x[0]
                        )
                        if st.button("🗑️ 删除关系", type="secondary"):
                            del kg['relations'][selected_rel_idx]
                            save_knowledge_graph(kg)
                            st.success("✅ 关系已删除")
                    else:
                        st.info("当前没有关系可删除")
                else:
                    st.info("当前没有关系可删除")
        else:
            st.info("当前没有实体可删除")

        st.markdown('</div>', unsafe_allow_html=True)'''

# 找到tab3的开始位置
start_marker_tab3 = '    with tab3:\n        # 手动编辑区'
start_pos_tab3 = content.find(start_marker_tab3)
if start_pos_tab3 != -1:
    # 查找下一个tab或功能块的开始作为结束位置
    next_markers = ['with tab4:', 'elif selected_nav', 'st.markdown("---")']
    end_positions = [content[pos:].find(marker) for marker in next_markers if content[pos:].find(marker) != -1]

    if end_positions:
        closest_end = min(pos for pos in end_positions if pos > 0)
        end_pos_tab3 = start_pos_tab3 + closest_end
    else:
        # 如果找不到下一个标记，就到文件末尾
        end_pos_tab3 = len(content)

    # 提取tab3前后的内容
    before_tab3 = content[:start_pos_tab3]
    after_tab3 = content[end_pos_tab3:]

    # 组合新代码
    updated_content = before_tab3 + correct_kg_edit_code + after_tab3

    # 写回文件
    with open('/home/baiyefeiyu/claude-workspace/MaterialSimilarity/src/main.py', 'w', encoding='utf-8') as f:
        f.write(updated_content)

    print("知识图谱编辑部分代码已替换并修复缩进")
else:
    print("未能找到tab3开始标记")

print("缩进修复完成")