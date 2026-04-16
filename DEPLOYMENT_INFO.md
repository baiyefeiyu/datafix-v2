# 北元化工物料相似度对比平台 - 部署详情

## 部署状态
- **状态**：运行中
- **访问地址**：http://localhost:8502 或 http://192.168.31.114:8502
- **端口**：8502 (已避开系统占用的80, 3000等端口)
- **部署方式**：Python虚拟环境 + Streamlit
- **应用路径**：/home/baiyefeiyu/claude-workspace/MaterialSimilarity

## 应用进程
PID: 20560
命令: python -c "import os os.environ['STREAMLIT_SERVER_PORT'] = '8502'..."

## 功能特性
- 物料相似度对比（支持Excel导入/导出）
- 中文文本处理（jieba分词 + TF-IDF算法）
- 混合架构算法（传统方法 + 中文预训练模型）
- 智能规格处理（如"72mm"与"72.mm"的识别）
- 知识图谱增强功能（可选扩展）
- 现代化To B系统UI界面（侧边栏导航 + 顶栏状态栏 + 卡片式布局）
- 相似度阈值调节
- 计算方法选择（传统/高级）
- 实时进度跟踪与任务取消功能
- 数据预览与统计摘要
- 交互式图表展示

## 目录结构
```
/home/baiyefeiyu/claude-workspace/MaterialSimilarity/
├── src/main.py              # 主应用代码（增强版，现代化UI）
├── scripts/
│   ├── install.sh          # 环境安装脚本
│   ├── start.sh            # 服务启动脚本
│   └── stop.sh             # 服务停止脚本
├── data/                    # 数据目录
├── wuliao/                  # 物料数据参考目录
├── Dockerfile               # Docker配置
├── docker-compose.yml       # Docker Compose配置
├── requirements.txt         # 依赖清单（含transformers, torch）
├── venv/                    # Python虚拟环境
└── beiyuan-material-data/   # 物料数据和知识图谱存储
```

## 使用说明
1. 访问 http://[服务器IP]:8502
2. 通过左侧导航栏选择功能模块（首页概览、物料对比、知识图谱、数据统计）
3. 在物料对比模块中：
   - 点击"下载标准模板"获取Excel模板
   - 上传填写好的物料数据
   - 选择相似度计算方法（传统/高级）
   - 设置相似度阈值
   - 点击"开始对比分析"进行处理
4. 实时查看分析进度，可随时终止任务
5. 浏览分析结果并下载Excel或CSV格式报告
6. （可选）使用知识图谱管理功能增强对比效果

## 管理命令
- **停止服务**：`pkill -f "streamlit run"`
- **查看日志**：`tail -f app_foreground.log`
- **重启服务**：使用上述相同的启动命令

## 技术栈
- **前端**：Streamlit Web界面 + 自定义CSS样式
- **后端**：Python + Pandas + Jieba + Scikit-learn
- **深度学习**：Transformers + PyTorch (CPU版)
- **部署**：Python虚拟环境
- **数据处理**：Excel文件导入导出

## 数据持久化
- 所有数据保存在 `./beiyuan-material-data` 目录中
- 包含上传的物料数据、分析结果和知识图谱