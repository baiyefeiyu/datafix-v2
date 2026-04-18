#!/bin/bash
# =========================================
# 北元化工物料相似度对比平台 - 一键安装脚本
# =========================================
# 使用说明：
#   chmod +x install.sh
#   ./install.sh
# =========================================

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=================================================="
echo "  北元化工物料相似度对比平台 - 安装脚本"
echo "=================================================="
echo ""

# 1. 检查 Python 版本
echo "📋 检查 Python 环境..."
PYTHON_VERSION=$(python3 --version 2>&1 || echo "未安装")
if [[ "$PYTHON_VERSION" == *"未安装"* ]]; then
    echo -e "${RED}❌ 错误：未检测到 Python3，请先安装 Python 3.10+${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Python: $PYTHON_VERSION${NC}"

# 2. 检查 NVIDIA 驱动（可选）
echo ""
echo "📋 检查 GPU 环境..."
if command -v nvidia-smi &> /dev/null; then
    GPU_INFO=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)
    echo -e "${GREEN}✓ GPU: $GPU_INFO${NC}"
else
    echo -e "${YELLOW}⚠ 未检测到 NVIDIA GPU，将使用 CPU 模式${NC}"
fi

# 3. 创建必要目录
echo ""
echo "📋 创建目录结构..."
mkdir -p data/uploads data/exports data/backups logs config
echo -e "${GREEN}✓ 目录创建完成${NC}"

# 4. 创建或检查虚拟环境
echo ""
echo "📋 配置 Python 虚拟环境..."
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi
source venv/bin/activate
echo -e "${GREEN}✓ 虚拟环境已激活${NC}"

# 5. 安装依赖
echo ""
echo "📋 安装 Python 依赖..."
if [ -f "requirements.txt" ]; then
    pip install --upgrade pip -q
    pip install -r requirements.txt
    echo -e "${GREEN}✓ 依赖安装完成${NC}"
else
    echo -e "${RED}❌ 错误：requirements.txt 不存在${NC}"
    exit 1
fi

# 6. 检查配置文件
echo ""
echo "📋 检查配置文件..."
if [ ! -f "config/similarity_rules.yaml" ]; then
    echo "创建默认配置文件..."
    mkdir -p config
    cat > config/similarity_rules.yaml << 'EOF'
# 相似度计算规则配置
key_difference_penalties:
  different_model_code: 0.2
  same_series_different_model: 0.5
  partial_code_difference: 0.6
  size_mismatch: 0.4
  concentration_mismatch: 0.5

similarity_threshold:
  default: 0.7
  minimum: 0.5
  maximum: 0.95
EOF
fi

if [ ! -f "config/system_config.yaml" ]; then
    echo "创建系统配置..."
    mkdir -p config
    cat > config/system_config.yaml << 'EOF'
# 系统配置
server:
  host: "0.0.0.0"
  port: 16601

gpu:
  enabled: true
  batch_size: 32
EOF
fi
echo -e "${GREEN}✓ 配置文件检查完成${NC}"

# 7. 设置执行权限
echo ""
echo "📋 设置脚本权限..."
chmod +x start.sh stop.sh restart.sh 2>/dev/null || true
chmod +x scripts/*.sh 2>/dev/null || true
echo -e "${GREEN}✓ 权限设置完成${NC}"

# 8. 安装总结
echo ""
echo "=================================================="
echo -e "${GREEN}✅ 安装完成！${NC}"
echo "=================================================="
echo ""
echo "启动服务："
echo "  ./start.sh"
echo ""
echo "停止服务："
echo "  ./stop.sh"
echo ""
echo "查看状态："
echo "  ./status.sh"
echo ""
echo "访问地址：http://localhost:16601"
echo ""
