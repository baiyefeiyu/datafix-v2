#!/bin/bash
# =========================================
# 北元化工物料相似度对比平台 - 状态检查脚本
# =========================================
# 使用说明：
#   chmod +x status.sh
#   ./status.sh
# =========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=================================================="
echo "  服务状态检查"
echo "=================================================="
echo ""

# 检查进程状态
PID_FILE=".streamlit.pid"
if [ -f "$PID_FILE" ]; then
    PID=$(cat $PID_FILE)
    if ps -p $PID > /dev/null 2>&1; then
        echo -e "服务状态：\033[0;32m运行中\033[0m"
        echo "进程 PID: $PID"
    else
        echo -e "服务状态：\033[0;31m已停止\033[0m (PID 文件存在但进程不存在)"
    fi
else
    # 尝试查找进程
    PID=$(ps aux | grep "streamlit run src/main_pro.py" | grep -v grep | awk '{print $2}')
    if [ -n "$PID" ]; then
        echo -e "服务状态：\033[0;32m运行中\033[0m"
        echo "进程 PID: $PID"
    else
        echo -e "服务状态：\033[0;31m已停止\033[0m"
    fi
fi

echo ""

# 检查端口
CONFIG_FILE="config/system_config.yaml"
if [ -f "$CONFIG_FILE" ]; then
    PORT=$(grep "port:" "$CONFIG_FILE" | awk '{print $2}' | tr -d '"')
fi
PORT=${PORT:-8501}
if command -v netstat &> /dev/null; then
    if netstat -tuln | grep -q ":$PORT "; then
        echo -e "端口 $PORT: \033[0;32m监听中\033[0m"
    else
        echo -e "端口 $PORT: \033[0;33m未监听\033[0m"
    fi
elif command -v ss &> /dev/null; then
    if ss -tuln | grep -q ":$PORT "; then
        echo -e "端口 $PORT: \033[0;32m监听中\033[0m"
    else
        echo -e "端口 $PORT: \033[0;33m未监听\033[0m"
    fi
fi

echo ""

# 检查虚拟环境
if [ -d "venv" ]; then
    echo -e "虚拟环境：\033[0;32m已安装\033[0m"
else
    echo -e "虚拟环境：\033[0;31m未安装\033[0m"
fi

# 检查 GPU
echo ""
echo "GPU 状态:"
if command -v nvidia-smi &> /dev/null; then
    nvidia-smi --query-gpu=index,name,memory.total --format=csv 2>/dev/null || echo "  无法获取 GPU 信息"
else
    echo "  未检测到 NVIDIA GPU"
fi

echo ""
echo "=================================================="
echo "快速操作:"
echo "  启动：./start.sh"
echo "  停止：./stop.sh"
echo "  重启：./restart.sh"
echo "  日志：tail -f logs/app.log"
echo "=================================================="
