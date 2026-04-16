# CLAUDE.md — 北元化工物料相似度对比平台

## 项目概述

- **名称**：北元化工物料相似度对比平台
- **技术栈**：Python + Streamlit + scikit-learn + PyTorch
- **核心功能**：Excel 导入物料数据，通过 TF-IDF + 编辑距离算法计算相似度，Web 界面展示结果
- **启动方式**：`streamlit run main.py` 或 `./scripts/start.sh`（Docker）

## 架构原则（必须遵守）

1. **稳定代码优先**
   - 已测试通过的代码不应因新需求被频繁修改
   - 新功能优先通过扩展（新函数 / 新模块）实现，而非修改已有代码
   - 修改已有代码前，必须先说明原因和影响范围

2. **分层不变性**
   - `src/` 下的核心相似度计算逻辑（`gpu_similarity.py`, `faiss_similarity.py` 等）修改前必须确认
   - 配置文件（`config/*.yaml`）的字段结构不要随意变更
   - UI 层（`main.py` 中的 Streamlit 组件）和业务逻辑层分离，不要混改

3. **最小改动原则**
   - 每次只改必须改的部分，不要顺手重构无关代码
   - 不要格式化已有代码、重命名变量、清理未使用导入 — 除非任务明确要求
   - 不要创建多个 "fix_*.py" 脚本，直接在源文件中修改

4. **禁止行为**
   - 不要删除已有功能除非明确要求
   - 不要修改 `requirements.txt`、`Dockerfile`、`docker-compose.yml` 除非要求
   - 不要添加多余注释、docstring、类型注解到已有代码

## 项目结构

```
main.py                          # Streamlit 主入口
requirements.txt                 # Python 依赖
config/
  similarity_rules.yaml          # 相似度规则配置
  system_config.yaml             # 系统配置
src/
  main.py                        # 核心主逻辑（另一个版本）
  gpu_similarity.py              # GPU 相似度计算
  faiss_similarity.py            # FAISS 向量检索
  kg_manager.py                  # 知识图谱管理
  ...
scripts/
  install.sh                     # 安装脚本
  start.sh / stop.sh             # 启停脚本
data/                            # 示例数据
test_data/                       # 测试数据
```

## 工作流程

1. 先读代码理解架构，再动手修改
2. 如果修改会影响已有功能，先说明
3. 每个独立功能完成后简要报告改了什么

## 沟通规则

- 用中文交流（技术术语、命令、代码保持英文）
- 简洁，不输出重复解释
