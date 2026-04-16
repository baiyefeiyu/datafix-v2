#!/bin/bash

# 北元化工物料相似度对比平台 - 停止脚本
# 作者: Claude Code Assistant
# 功能: 一键停止平台服务

set -e  # 遇到错误立即退出

echo "🛑 北元化工物料相似度对比平台 - 停止脚本"
echo "========================================"

# 检查当前目录是否有docker-compose.yml
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ 未找到 docker-compose.yml 文件"
    echo "请确保在北元化工物料相似度对比平台根目录下运行此脚本"
    exit 1
fi

# 检查容器是否正在运行
if [ "$(docker ps -q -f name=beiyuan-material-platform)" ]; then
    echo "🐳 检测到正在运行的服务，正在停止..."
    docker-compose down

    echo "✅ 服务已停止"
else
    # 检查是否有已创建但停止的容器
    if [ "$(docker ps -aq -f name=beiyuan-material-platform)" ]; then
        echo "🧹 检测到已停止的容器，正在清理..."
        docker-compose down
        echo "✅ 容器已清理"
    else
        echo "ℹ️  未检测到相关容器"
    fi
fi

# 检查是否仍有容器在运行
if [ "$(docker ps -q -f name=beiyuan-material-platform)" ]; then
    echo "⚠️  强制停止容器..."
    docker-compose kill
    docker-compose down -v
    echo "✅ 容器已强制停止"
fi

echo ""
echo "🎯 服务已停止"
echo ""
echo "💾 重要提醒："
echo "   所有数据已保存在 ./beiyuan-material-data 目录中"
echo "   数据在容器外部持久化存储，不会因为服务停止而丢失"
echo ""
echo "🚀 重新启动服务请运行: ./scripts/start.sh"