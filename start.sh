#!/bin/bash
# =========================================
# 北元化工物料相似度对比平台 - 启动脚本
# =========================================
# 使用说明：
#   chmod +x start.sh
#   ./start.sh
# =========================================

set -e

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 加载配置文件
CONFIG_FILE="config/system_config.yaml"
if [ -f "$CONFIG_FILE" ]; then
    # 从配置文件读取端口
    PORT=$(grep "port:" "$CONFIG_FILE" | awk '{print $2}' | tr -d '"')
    PORT=${PORT:-8501}
else
    PORT=8501
fi

# 加载 GPU 配置
GPU_ENABLED=$(grep "enabled:" "$CONFIG_FILE" 2>/dev/null | head -1 | awk '{print $2}' | tr -d '"')
GPU_ENABLED=${GPU_ENABLED:-true}

echo "=================================================="
echo "  北元化工物料相似度对比平台"
echo "=================================================="
echo ""

# 激活虚拟环境
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "❌ 虚拟环境不存在，请先运行 ./install.sh"
    exit 1
fi

# 设置 GPU 环境变量
if [ "$GPU_ENABLED" = "true" ]; then
    export CUDA_VISIBLE_DEVICES=0
    export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512
    echo "🚀 GPU 加速模式"
else
    export CUDA_VISIBLE_DEVICES=""
    echo "💻 CPU 模式"
fi

# 检查是否已有进程运行
EXISTING_PID=$(ps aux | grep "streamlit run src/main_pro.py" | grep -v grep | awk '{print $2}')
if [ -n "$EXISTING_PID" ]; then
    echo "⚠ 检测到已有进程运行 (PID: $EXISTINGPID)，先停止..."
    kill $EXISTING_PID 2>/dev/null || true
    sleep 2
fi

# 创建日志目录
mkdir -p logs

# 启动服务
echo "🚀 启动服务..."
echo "   端口：$PORT"
echo "   地址：http://localhost:$PORT"
echo ""

nohup venv/bin/python -m streamlit run src/main_pro.py \
    --server.port=$PORT \
    --server.address=0.0.0.0 \
    --server.headless=true \
    --server.enableXsrfProtection=false \
    > logs/app.log 2>&1 &

PID=$!
echo $PID > .streamlit.pid

# 等待启动
sleep 3

# 检查启动状态
if ps -p $PID > /dev/null 2>&1; then
    echo "=================================================="
    echo -e "✅ 服务启动成功！"
    echo "=================================================="
    echo "   PID: $PID"
    echo "   端口：$PORT"
    echo "   日志：logs/app.log"
    echo ""
    echo "   访问地址：http://localhost:$PORT"
    echo "   停止服务：./stop.sh"
    echo "=================================================="
else
    echo "❌ 服务启动失败，请查看日志：logs/app.log"
    exit 1
fi
