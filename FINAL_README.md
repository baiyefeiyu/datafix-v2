# 北元化工物料相似度对比平台

## 项目简介

本项目为陕西北元化工专门开发的物料相似度对比平台，旨在解决物料数据中存在的"同物异名"问题。通过智能化的中文文本相似度算法，自动发现描述方式不同但实质相同的物料记录，从而减少数据冗余，提高物料管理效率。

### 核心解决的问题
- 物料长描述相同/同义但编码重复
- "PVC树脂SG-5级 工业用" 与 "工业级PVC树脂SG5型" 等同物异名现象
- 物料数据去重与规范化管理

## 架构概览

```
beiyuan-material-platform/
├── src/
│   └── main.py              # Streamlit Web应用主入口
├── scripts/
│   ├── install.sh           # 环境安装脚本
│   ├── start.sh             # 服务启动脚本
│   └── stop.sh              # 服务停止脚本
├── data/                    # 数据目录（持久化）
├── Dockerfile               # Docker镜像定义
├── docker-compose.yml       # 容器编排配置
├── requirements.txt         # Python依赖清单
├── quick-start.sh           # 一键部署脚本
└── README.md               # 本文件
```

## 核心功能

### 1. 物料相似度算法
- **主算法**：基于jieba分词和TF-IDF的语义相似度计算
- **辅算法**：Levenshtein编辑距离，处理精确匹配
- **加权融合**：长描述权重80%，物料名称权重20%
- **多阈值支持**：灵活调节相似度判断标准

### 2. Web界面功能
- Excel导入与模板支持
- 相似度阈值调节
- 相似物料对展示
- 结果可视化与导出

### 3. 一键部署
- 自动安装Docker环境
- 自动启动容器化服务
- 持久化数据存储

## 快速开始

### 方法一：一键部署（推荐）
```bash
# 进入项目目录
cd /path/to/beiyuan-material-platform

# 执行一键部署
chmod +x quick-start.sh
./quick-start.sh
```

### 方法二：分步部署
```bash
# 1. 安装环境
chmod +x scripts/install.sh
./scripts/install.sh

# 2. 启动服务
chmod +x scripts/start.sh
./scripts/start.sh
```

### 访问平台
服务启动后，在浏览器访问：`http://[Linux服务器IP]:16601`

## 使用指南

### 1. 数据准备
- 点击平台首页"下载物料导入模板"
- 按照模板格式准备物料数据
- 必须包含字段：`物料编码`、`物料名称`、`物料长描述`

### 2. 相似度分析
- 上传准备好的Excel文件
- 设置相似度阈值（默认0.7）
- 点击"开始对比相似物料"
- 查看分析结果

### 3. 结果处理
- 相似物料按分数降序排列
- 支持下载结果Excel文件
- 提供相似度分布图表

## 技术细节

### 相似度计算公式
```
overall_sim = 0.8 * desc_similarity + 0.2 * name_similarity
```

### 中文处理流程
1. **jieba分词**：精确的中文词汇切分
2. **TF-IDF向量化**：文本特征提取
3. **余弦相似度**：语义相近度量
4. **编辑距离**：字符相似度计算

### 数据持久化
- 所有数据存储在 `./beiyuan-material-data` 目录
- 容器内外数据同步，确保数据安全
- 服务重启不影响数据保存

## 管理脚本

### install.sh
- 自动检测Linux发行版
- 自动安装Docker和Docker Compose
- 适配Debian/Ubuntu/CentOS/RHEL等主流系统

### start.sh
- 自动构建并启动Docker容器
- 挂载数据卷确保数据持久化
- 提供访问地址和状态信息

### stop.sh
- 安全停止容器服务
- 保留数据目录不被删除
- 提供停止状态确认

## 依赖清单

- **Python**: 3.11+
- **Pandas**: 数据处理
- **Jieba**: 中文分词
- **Scikit-learn**: 机器学习算法
- **Streamlit**: Web界面
- **Openpyxl**: Excel文件处理
- **Docker**: 容器化部署
- **Docker Compose**: 容器编排

## 安全与合规

- **本地部署**：数据不出域，保障信息安全
- **最小权限**：严格按照功能需要配置权限
- **容器隔离**：Docker容器提供进程隔离
- **数据加密**：传输和存储均遵循安全规范

## 维护与扩展

### 日常维护
- 定期备份 `./beiyuan-material-data` 目录
- 监控容器运行状态
- 检查日志文件异常信息

### 性能调优
- 调整相似度阈值适应业务需求
- 优化文本预处理规则
- 扩展更多文本特征算法

### 功能扩展
- 集成深度学习模型
- 支持实时流式处理
- 增加多语言支持

## 技术支持

如遇问题，请联系项目开发团队：
- 检查 `./scripts/start.sh` 输出的详细状态
- 查看Docker容器日志：`docker logs beiyuan-material-platform`
- 确认防火墙和网络策略允许16601端口访问

---
**北元化工物料相似度对比平台** | 陕北元化工专用 | 企业数字化转型工具