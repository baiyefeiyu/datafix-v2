# 北元化工物料相似度对比平台 - 部署文档

> 本文档用于指导在不同服务器上快速部署物料相似度对比平台

---

## 📦 快速部署（推荐）

### 前置条件

- **操作系统**: Ubuntu 20.04+ / Debian 11+ / CentOS 8+
- **Python**: 3.10 或更高版本
- **GPU** (可选): NVIDIA 显卡 + 驱动

### 一键部署

```bash
# 1. 上传或克隆项目到服务器
# 2. 进入项目目录
cd /path/to/complete_material_similarity_dev

# 3. 赋予执行权限
chmod +x install.sh start.sh stop.sh restart.sh status.sh

# 4. 执行安装
./install.sh

# 5. 启动服务
./start.sh

# 6. 访问服务
# 浏览器打开：http://服务器 IP:16601
```

---

## 📁 项目结构

```
complete_material_similarity_dev/
├── src/                          # 源代码目录
│   ├── main_pro.py               # 主程序（Web 界面）
│   ├── gpu_similarity.py         # GPU 相似度计算引擎
│   ├── progress_monitor.py       # 进度监控模块
│   └── kg_manager.py             # 知识图谱管理模块
├── config/                       # 配置文件目录
│   ├── similarity_rules.yaml     # 相似度计算规则（重要！）
│   └── system_config.yaml        # 系统配置
├── data/                         # 数据目录
│   ├── uploads/                  # 上传文件临时目录
│   ├── exports/                  # 导出结果目录
│   └── backups/                  # 备份目录
├── logs/                         # 日志目录
│   └── app.log                   # 应用日志
├── venv/                         # Python 虚拟环境（安装后生成）
├── install.sh                    # 一键安装脚本
├── start.sh                      # 启动脚本
├── stop.sh                       # 停止脚本
├── restart.sh                    # 重启脚本
├── status.sh                     # 状态检查脚本
└── requirements.txt              # Python 依赖清单
```

---

## ⚙️ 配置文件说明

### 1. `config/similarity_rules.yaml` - 相似度计算规则

**此文件决定了什么物料会被判定为相似，跨服务器部署时必须复制！**

```yaml
# 关键差异惩罚系数
key_difference_penalties:
  # 完全不同的型号代码（如 HPV vs LQ-TBPD）→ 相似度降至 20%
  different_model_code: 0.2

  # 同系列不同型号（如 SG-5 vs SG-3）→ 相似度降至 50%
  same_series_different_model: 0.5

  # 部分代码差异（如 CNP vs BNP）→ 相似度降至 60%
  partial_code_difference: 0.6

  # 规格尺寸不同（如 35×85×5cm vs 40×40×5cm）→ 相似度降至 40%
  #   - 金手指胶带 40mm×33000mm×0.1mm vs 20mm×33000mm×0.06mm
  #   - 热熔胶带 75mm vs 75mm×5m（格式/规格都不同）
  size_mismatch: 0.4

  # 浓度/纯度不同（如 75% vs 95%）→ 相似度降至 50%
  concentration_mismatch: 0.5
```

**调整建议：**
| 场景 | 调整项 | 操作 |
|------|--------|------|
| 太多误判 | 所有系数 | 调低 0.1-0.2 |
| 漏掉相似物料 | 所有系数 | 调高 0.1-0.2 |
| 不同型号误判 | different_model_code | 调低至 0.1 |
| 不同规格误判 | size_mismatch | 调低至 0.2-0.3 |

**产品类型识别规则（通用算法）：**

系统采用**核心词 + 排除规则**的通用识别框架，自动识别产品类型：

| 优先级 | 产品类型 | 核心词 | 排除词 | 示例 |
|--------|---------|--------|--------|------|
| 1 | 布类 | 布 | 胶带、自融带、密封带 | 硅胶布、玻纤布 |
| 2 | 胶带类 | 胶带 | - | 热熔胶带、自封胶带、金手指胶带 |
| 3 | 自融带类 | 自融、密封带、堵漏带 | 胶带 | 自适应永久性自融带 |
| 4 | 托盘类 | 托盘、栈板 | - | PP 托盘、栈板 |
| 5 | 化学品 | 引发剂、固化剂、催化剂、助剂、氨水、溶液、润滑油、液压油、冷却液、清洗液 | 胶 | 聚合引发剂 CNP、氨水 |
| 6 | 型材类 | 型材、管材、棒材、管、棒 | 胶 | PVC 管、橡胶管 |
| 7 | 胶类 | 胶 | 胶带、布、自融、管、棒、型材 | 带压堵漏胶、密封胶 |

**算法逻辑：**

采用**规则 + 模型混合判断**策略，提升准确率：

1. **优先规则判断**：规则匹配明确 → 直接判定（速度快、准确率高）
2. **模型语义辅助**：规则无法判断 → 使用 BERT 模型计算名称语义相似度
3. **综合决策**：
   - 规则判断不同类型 → 惩罚系数 0.1（直接排除）
   - 规则同类 + 名称语义相似度高 → 继续检查规格型号
   - 规则无法判断 + 名称语义相似度低 → 惩罚系数 0.2（可能不同类）

**名称语义相似度阈值**：默认 0.65，可在配置文件中调整

**新增类型：** 在 `src/gpu_similarity.py` 的 `PRODUCT_CATEGORIES` 字典中添加即可，无需修改代码逻辑。

**颜色差异识别：**
- 支持识别：黄色、白色、黑色、红色、蓝色、绿色、灰色、棕色、紫色、橙色、粉色、青色、透明
- 颜色不同惩罚系数：0.3
- 示例：PVC 重载地胶 黄色 vs 白色 → 不同物料

### 2. `config/system_config.yaml` - 系统配置

```yaml
server:
  host: "0.0.0.0"    # 监听地址
  port: 16601         # 服务端口

gpu:
  enabled: true              # 是否启用 GPU
  batch_size: 32             # BERT 批次大小（根据显存调整）
  model_name: "bert-base-chinese"
```

---

## 🔧 常见问题排查

### 问题 1：服务无法启动

```bash
# 查看日志
tail -f logs/app.log

# 检查端口占用
netstat -tuln | grep 16601

# 强制停止后重启
./stop.sh
./start.sh
```

### 问题 2：GPU 不可用

```bash
# 检查 NVIDIA 驱动
nvidia-smi

# 如果没有输出，需要安装 NVIDIA 驱动
# Ubuntu/Debian:
sudo apt install nvidia-driver-535

# 重启后验证
nvidia-smi
```

### 问题 3：模型下载失败

BERT 模型首次运行会自动下载，如果网络问题导致失败：

```bash
# 方法 1：使用镜像站
export HF_ENDPOINT=https://hf-mirror.com
./start.sh

# 方法 2：手动下载模型
mkdir -p ~/.cache/huggingface/hub
# 从其他机器复制已下载的模型
```

### 问题 4：相似度判断不准确

**调整惩罚系数：**

1. 编辑 `config/similarity_rules.yaml`
2. 根据实际情况调整系数
3. 重启服务 `./restart.sh`

**示例场景：**

| 场景 | 调整项 | 原值 | 建议新值 |
|------|--------|------|----------|
| "HPV"和"LQ-TBPD"被判相似 | different_model_code | 0.2 | 0.1 |
| "SG-5"和"SG-3"没被判相似 | same_series_different_model | 0.5 | 0.7 |
| 不同尺寸托盘被判相似 | size_mismatch | 0.4 | 0.2 |
| 不同颜色物料被判相似 | 颜色识别（代码中） | - | 检查颜色关键词 |

**常见问题排查：**

| 问题现象 | 可能原因 | 解决方案 |
|----------|---------|----------|
| 胶类和布类被判相似 | 产品类型未识别 | 检查是否包含"堵漏胶"、"硅胶布"等关键词 |
| 引发剂和胶类被判相似 | 化学品未识别为独立类型 | 代码已自动识别"引发剂"、"固化剂" |
| 不同颜色被判相似 | 颜色关键词不在识别列表 | 在代码中添加颜色词到 `color_keywords` 列表 |
| 尺寸规格不同但被判相似 | 尺寸格式不标准 | 检查描述中是否包含明确的尺寸信息 |

---

## 🚀 跨服务器迁移

### 完整迁移（推荐）

```bash
# 源服务器：打包项目（排除虚拟环境）
cd /path/to/complete_material_similarity_dev
tar --exclude='venv' --exclude='logs' --exclude='data' \
    -czf material_similarity.tar.gz .

# 上传到新服务器
scp material_similarity.tar.gz user@new-server:/tmp/

# 新服务器：解压部署
cd /desired/path
tar -xzf /tmp/material_similarity.tar.gz
./install.sh
./start.sh
```

### 仅迁移配置（保持规则一致）

如果只需保持相似度判断规则一致，只需复制配置文件：

```bash
# 复制这两个文件到新服务器的相同位置
scp config/similarity_rules.yaml user@new-server:/path/config/
scp config/system_config.yaml user@new-server:/path/config/

# 重启服务
ssh user@new-server "cd /path && ./restart.sh"
```

---

## 📋 服务管理命令

| 命令 | 说明 |
|------|------|
| `./start.sh` | 启动服务 |
| `./stop.sh` | 停止服务 |
| `./restart.sh` | 重启服务 |
| `./status.sh` | 查看状态 |
| `tail -f logs/app.log` | 查看实时日志 |

---

## 📞 技术支持

如遇到问题，请提供以下信息：

1. 操作系统版本：`cat /etc/os-release`
2. Python 版本：`python3 --version`
3. GPU 信息：`nvidia-smi`
4. 错误日志：`tail -50 logs/app.log`

---

**最后更新**: 2026-03-24
**版本**: v3.1
