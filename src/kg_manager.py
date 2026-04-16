"""
知识图谱管理模块
支持 Excel 导入/导出、页面增删改查
"""
import pandas as pd
import json
from pathlib import Path
from io import BytesIO
from datetime import datetime


class KnowledgeGraphManager:
    """知识图谱管理器"""

    def __init__(self, data_dir="./beiyuan-material-data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.kg_file = self.data_dir / "knowledge_graph.json"
        self.template_file = self.data_dir / "knowledge_graph_template.xlsx"

    def load(self):
        """加载知识图谱"""
        if self.kg_file.exists():
            with open(self.kg_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"entities": {}, "relations": []}

    def save(self, kg_data):
        """保存知识图谱"""
        with open(self.kg_file, 'w', encoding='utf-8') as f:
            json.dump(kg_data, f, ensure_ascii=False, indent=2, default=str)

    def get_template_df(self):
        """获取知识图谱 Excel 模板 DataFrame"""
        template_data = {
            '实体 ID': ['ENT001', 'ENT002', 'ENT003'],
            '实体名称': ['PVC 树脂 SG-5 型', '聚氯乙烯树脂 SG5', 'PVC 颗粒工业级'],
            '实体类型': ['物料', '物料', '物料'],
            '属性': [
                '{"规格": "SG-5", "用途": "管材生产", "形态": "白色粉末"}',
                '{"规格": "SG5", "用途": "工业", "形态": "粉末"}',
                '{"规格": "工业级", "用途": "挤出成型", "形态": "颗粒"}'
            ],
            '关联实体 ID': ['ENT002', 'ENT001', 'ENT001'],
            '关系类型': ['同类物料', '同类物料', '相关物料'],
            '关系强度': [0.9, 0.9, 0.7],
            '备注': ['主力产品', '别名', '相关产品']
        }
        return pd.DataFrame(template_data)

    def export_template(self, file_path=None):
        """导出知识图谱模板到 Excel"""
        if file_path is None:
            file_path = self.template_file

        df = self.get_template_df()
        df.to_excel(file_path, index=False, sheet_name='知识图谱模板')
        return file_path

    def export_template_to_bytes(self):
        """导出模板为字节流"""
        output = BytesIO()
        df = self.get_template_df()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='知识图谱模板')
        return output.getvalue()

    def import_from_excel(self, file_path_or_df):
        """从 Excel 导入知识图谱"""
        try:
            if isinstance(file_path_or_df, pd.DataFrame):
                df = file_path_or_df
            else:
                df = pd.read_excel(file_path_or_df)

            kg_data = {"entities": {}, "relations": []}

            for _, row in df.iterrows():
                entity_id = str(row.get('实体 ID', '')).strip()
                if not entity_id or entity_id == 'nan':
                    continue

                entity_name = str(row.get('实体名称', '') or '')
                entity_type = str(row.get('实体类型', '物料') or '物料')

                # 解析属性
                attributes_str = str(row.get('属性', '{}') or '{}')
                try:
                    attributes = json.loads(attributes_str) if attributes_str.startswith('{') else {}
                except:
                    attributes = {}

                # 添加实体
                kg_data["entities"][entity_id] = {
                    "name": entity_name,
                    "type": entity_type,
                    "attributes": attributes,
                    "created_at": datetime.now().isoformat()
                }

                # 添加关系
                related_id = str(row.get('关联实体 ID', '')).strip()
                relation_type = str(row.get('关系类型', '') or '')
                relation_strength = row.get('关系强度', 0.5)

                if pd.isna(relation_strength):
                    relation_strength = 0.5

                if related_id and related_id != 'nan' and relation_type:
                    kg_data["relations"].append({
                        "from": entity_id,
                        "to": related_id,
                        "type": relation_type,
                        "strength": float(relation_strength),
                        "created_at": datetime.now().isoformat()
                    })

            return kg_data

        except Exception as e:
            raise Exception(f"导入失败：{str(e)}")

    def to_dataframe(self, kg_data=None):
        """将知识图谱转换为 DataFrame（用于显示和编辑）"""
        if kg_data is None:
            kg_data = self.load()

        rows = []
        entities = kg_data.get('entities', {})
        relations = kg_data.get('relations', [])

        # 为每个实体创建一行
        for entity_id, entity in entities.items():
            # 查找该实体的关系
            entity_relations = [r for r in relations if r.get('from') == entity_id]

            for i, rel in enumerate(entity_relations) if entity_relations else [(None, None)]:
                row = {
                    '实体 ID': entity_id,
                    '实体名称': entity.get('name', ''),
                    '实体类型': entity.get('type', '物料'),
                    '属性': json.dumps(entity.get('attributes', {}), ensure_ascii=False),
                    '关联实体 ID': rel.get('to', '') if rel else '',
                    '关系类型': rel.get('type', '') if rel else '',
                    '关系强度': rel.get('strength', 0.5) if rel else 0.5,
                    '备注': entity.get('attributes', {}).get('备注', '')
                }
                rows.append(row)

            if not entity_relations:
                rows.append({
                    '实体 ID': entity_id,
                    '实体名称': entity.get('name', ''),
                    '实体类型': entity.get('type', '物料'),
                    '属性': json.dumps(entity.get('attributes', {}), ensure_ascii=False),
                    '关联实体 ID': '',
                    '关系类型': '',
                    '关系强度': 0.5,
                    '备注': ''
                })

        return pd.DataFrame(rows)

    def add_entity(self, kg_data, entity_id, name, entity_type='物料', attributes=None):
        """添加实体"""
        if entity_id in kg_data['entities']:
            return False, "实体 ID 已存在"

        kg_data['entities'][entity_id] = {
            'name': name,
            'type': entity_type,
            'attributes': attributes or {},
            'created_at': datetime.now().isoformat()
        }
        return True, "添加成功"

    def update_entity(self, kg_data, entity_id, name=None, entity_type=None, attributes=None):
        """更新实体"""
        if entity_id not in kg_data['entities']:
            return False, "实体不存在"

        if name:
            kg_data['entities'][entity_id]['name'] = name
        if entity_type:
            kg_data['entities'][entity_id]['type'] = entity_type
        if attributes:
            kg_data['entities'][entity_id]['attributes'] = attributes
        kg_data['entities'][entity_id]['updated_at'] = datetime.now().isoformat()

        return True, "更新成功"

    def delete_entity(self, kg_data, entity_id):
        """删除实体及相关关系"""
        if entity_id not in kg_data['entities']:
            return False, "实体不存在"

        del kg_data['entities'][entity_id]

        # 删除相关关系
        kg_data['relations'] = [
            r for r in kg_data['relations']
            if r.get('from') != entity_id and r.get('to') != entity_id
        ]

        return True, "删除成功"

    def add_relation(self, kg_data, from_id, to_id, relation_type, strength=0.5):
        """添加关系"""
        if from_id not in kg_data['entities']:
            return False, "源实体不存在"
        if to_id not in kg_data['entities']:
            return False, "目标实体不存在"

        # 检查是否已存在
        for r in kg_data['relations']:
            if r['from'] == from_id and r['to'] == to_id:
                return False, "关系已存在"

        kg_data['relations'].append({
            'from': from_id,
            'to': to_id,
            'type': relation_type,
            'strength': strength,
            'created_at': datetime.now().isoformat()
        })
        return True, "添加成功"

    def get_stats(self, kg_data=None):
        """获取统计信息"""
        if kg_data is None:
            kg_data = self.load()

        entities = kg_data.get('entities', {})
        relations = kg_data.get('relations', [])

        # 统计实体类型
        type_counts = {}
        for entity in entities.values():
            t = entity.get('type', '未知')
            type_counts[t] = type_counts.get(t, 0) + 1

        # 统计关系类型
        relation_types = {}
        for rel in relations:
            t = rel.get('type', '未知')
            relation_types[t] = relation_types.get(t, 0) + 1

        return {
            'entity_count': len(entities),
            'relation_count': len(relations),
            'entity_types': type_counts,
            'relation_types': relation_types
        }


# 全局实例
kg_manager = KnowledgeGraphManager()
