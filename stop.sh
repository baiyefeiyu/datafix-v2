#!/bin/bash
# =========================================
# 北元化工物料相似度对比平台 - 停止脚本
# =========================================
# 使用说明：
#   chmod +x stop.sh
#   ./stop.sh
# =========================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=================================================="
echo "  停止服务..."
echo "=================================================="

# 检查 PID 文件
if [ -f ".streamlit.pid" ]; then
    PID=$(cat .streamlit.pid)
    if ps -p $PID > /dev/null 2>&1; then
        echo "停止进程 (PID: $PID)..."
        kill $PID 2>/dev/null || true
        sleep 2
        echo "✅ 服务已停止"
    else
        echo "⚠ 进程 (PID: $PID) 已不存在"
    fi
    rm -f .streamlit.pid
else
    # 尝试通过进程名查找
    PIDS=$(ps aux | grep "streamlit run src/main_pro.py" | grep -v grep | awk '{print $2}')
    if [ -n "$PIDS" ]; then
        echo "停止所有相关进程..."
        for PID in $PIDS; do
            kill $PID 2>/dev/null || true
            echo "  已停止进程：$PID"
        done
        echo "✅ 服务已停止"
    else
        echo "⚠ 未检测到运行的服务"
    fi
fi

# 清理
pkill -f "streamlit run src/main_pro.py" 2>/dev/null || true

echo "=================================================="
