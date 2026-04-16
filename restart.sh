#!/bin/bash
# =========================================
# 北元化工物料相似度对比平台 - 重启脚本
# =========================================
# 使用说明：
#   chmod +x restart.sh
#   ./restart.sh
# =========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🔄 重启服务..."
echo ""

# 停止服务
./stop.sh

echo ""
sleep 2

# 启动服务
./start.sh
