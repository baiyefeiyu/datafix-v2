#!/bin/bash

# 北元化工物料相似度对比平台 - 启动脚本
# 作者: Claude Code Assistant
# 功能: 一键启动平台服务

set -e  # 遇到错误立即退出

echo "🚀 北元化工物料相似度对比平台 - 启动脚本"
echo "========================================"

# 检查Docker是否运行
if ! systemctl is-active --quiet docker; then
    echo "⚠️  Docker服务未运行，尝试启动..."
    sudo systemctl start docker
    if ! systemctl is-active --quiet docker; then
        echo "❌ 无法启动Docker服务，请手动启动后再运行此脚本"
        exit 1
    fi
fi

# 检查当前目录是否有docker-compose.yml
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ 未找到 docker-compose.yml 文件"
    echo "请确保在北元化工物料相似度对比平台根目录下运行此脚本"
    exit 1
fi

# 创建数据目录
DATA_DIR="./beiyuan-material-data"
LOGS_DIR="./logs"

mkdir -p "$DATA_DIR"
mkdir -p "$LOGS_DIR"

echo "📁 确保数据目录存在: $DATA_DIR"
echo "📁 确保日志目录存在: $LOGS_DIR"

# 检查是否有已存在的容器
if [ "$(docker ps -q -f name=beiyuan-material-platform)" ]; then
    echo "🔄 发现已运行的容器，正在停止..."
    docker-compose down
fi

# 检查是否有停止的容器
if [ "$(docker ps -aq -f name=beiyuan-material-platform)" ]; then
    echo "🧹 发现已停止的容器，正在清理..."
    docker-compose down
fi

echo "🐳 正在构建并启动容器..."
docker-compose up -d --build

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 10

# 检查容器状态
if docker ps | grep -q "beiyuan-material-platform"; then
    # 获取服务器IP
    SERVER_IP=$(hostname -I | awk '{print $1}')
    if [ -z "$SERVER_IP" ] || [ "$SERVER_IP" = "127.0.0.1" ]; then
        SERVER_IP="localhost"
    fi

    echo ""
    echo "🎉 服务启动成功！"
    echo ""
    echo "🌐 访问地址: http://$SERVER_IP:8502"
    echo "📊 服务状态: 运行中"
    echo "💾 数据目录: $(pwd)/beiyuan-material-data (持久化存储)"
    echo ""
    echo "📖 使用说明:"
    echo "   1. 在浏览器中打开上面的访问地址"
    echo "   2. 点击'下载物料导入模板'按钮获取Excel模板"
    echo "   3. 填写物料数据并上传进行相似度对比"
    echo "   4. 分析结果会自动保存到数据目录"
    echo ""
    echo "🔧 常用命令:"
    echo "   - 查看服务日志: docker-compose logs -f"
    echo "   - 停止服务: ./scripts/stop.sh"
    echo "   - 重启服务: ./scripts/stop.sh && ./scripts/start.sh"
else
    echo "❌ 服务启动失败"
    echo "看查看日志了解详细信息:"
    echo "  docker-compose logs"
    exit 1
fi