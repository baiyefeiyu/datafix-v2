#!/bin/bash

# 北元化工物料相似度对比平台 - 快速启动脚本
# 一键安装并启动整个平台

echo "🧪 北元化工物料相似度对比平台 - 快速部署"
echo "========================================="

# 检查是否在项目根目录
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ 未找到 docker-compose.yml，确保在项目根目录执行此脚本"
    exit 1
fi

# 检查是否已安装Docker
if ! command -v docker &> /dev/null; then
    echo "🐳 检测到未安装Docker，开始安装..."
    chmod +x scripts/install.sh
    ./scripts/install.sh
else
    echo "✅ Docker 已安装"
fi

# 启动服务
echo "🚀 正在启动北元化工物料相似度对比平台..."
chmod +x scripts/start.sh
./scripts/start.sh

echo ""
echo "🎉 部署完成！"
echo "🌐 请在浏览器中访问: http://$(hostname -I | awk '{print $1}'):16601"
echo "📋 按照页面指引开始使用物料相似度对比功能"