#!/bin/bash

# 北元化工物料相似度对比平台 - 安装脚本
# 作者: Claude Code Assistant
# 功能: 自动安装Docker和Docker Compose

set -e  # 遇到错误立即退出

echo "🧪 北元化工物料相似度对比平台 - 环境安装脚本"
echo "==========================================="

# 检测Linux发行版
detect_distro() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        DISTRO=$ID
        VERSION=$VERSION_ID
    elif type lsb_release >/dev/null 2>&1; then
        DISTRO=$(lsb_release -si)
        VERSION=$(lsb_release -sr)
    else
        echo "❌ 无法检测Linux发行版"
        exit 1
    fi
}

# 安装Docker (适用于Debian/Ubuntu)
install_docker_debian() {
    echo "📦 正在为Debian/Ubuntu系统安装Docker..."

    # 更新包索引
    sudo apt-get update

    # 安装必要包
    sudo apt-get install -y ca-certificates curl gnupg lsb-release

    # 添加Docker官方GPG密钥
    sudo mkdir -p /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

    # 设置仓库
    case $VERSION in
        20.*|22.*|24.*)
            UBUNTU_CODENAME=focal  # focal (20.04), jammy (22.04), noble (24.04)
            ;;
        *)
            # 尝试获取codename
            UBUNTU_CODENAME=$(lsb_release -cs)
            ;;
    esac

    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $UBUNTU_CODENAME stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

    # 更新包索引并安装Docker
    sudo apt-get update
    sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
}

# 安装Docker (适用于CentOS/RHEL)
install_docker_redhat() {
    echo "📦 正在为CentOS/RHEL系统安装Docker..."

    # 安装必要包
    sudo yum update -y
    sudo yum install -y yum-utils

    # 添加Docker仓库
    sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo

    # 安装Docker
    sudo yum install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

    # 启动Docker服务
    sudo systemctl start docker
    sudo systemctl enable docker
}

# 安装Docker (适用于Amazon Linux 2)
install_docker_amzn() {
    echo "📦 正在为Amazon Linux 2系统安装Docker..."

    # 更新系统
    sudo yum update -y

    # 安装Docker
    sudo amazon-linux-extras install docker -y

    # 启动Docker服务
    sudo service docker start
    sudo usermod -a -G docker $(whoami)

    # 安装Docker Compose插件
    COMPOSE_VERSION=$(curl -s https://api.github.com/repos/docker/compose/releases/latest | grep 'tag_name' | cut -d '"' -f 4)
    sudo curl -L "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    sudo chmod +x /usr/local/bin/docker-compose
}

# 检查Docker是否已安装
check_docker() {
    if command -v docker &> /dev/null; then
        echo "✅ Docker 已安装，版本: $(docker --version)"
        return 0
    else
        return 1
    fi
}

# 检查Docker Compose是否已安装
check_docker_compose() {
    if command -v docker compose &> /dev/null; then
        echo "✅ Docker Compose 已安装，版本: $(docker compose version)"
        return 0
    else
        return 1
    fi
}

# 主安装流程
main() {
    detect_distro
    echo "检测到系统: $DISTRO $VERSION"

    if check_docker && check_docker_compose; then
        echo "✅ Docker 和 Docker Compose 已安装，跳过安装步骤"
        return 0
    fi

    case $DISTRO in
        ubuntu|debian)
            install_docker_debian
            ;;
        centos|rhel|rocky|almalinux)
            install_docker_redhat
            ;;
        amzn)
            install_docker_amzn
            ;;
        *)
            echo "⚠️  检测到不支持的系统: $DISTRO"
            echo "请手动安装Docker和Docker Compose，然后重新运行此脚本"
            exit 1
            ;;
    esac

    # 验证安装
    if ! check_docker; then
        echo "❌ Docker 安装失败"
        exit 1
    fi

    if ! check_docker_compose; then
        echo "❌ Docker Compose 安装失败"
        exit 1
    fi

    # 将当前用户添加到docker组（避免每次都需要sudo）
    sudo usermod -aG docker $USER

    echo ""
    echo "🎉 环境安装完成！"
    echo ""
    echo "重要提示："
    echo "1. 请重新登录系统或执行 'newgrp docker' 使用户组生效"
    echo "2. 接下来请运行 './start.sh' 启动平台服务"
    echo "3. 服务启动后访问 http://[Linux服务器IP]:16601"
    echo ""
    echo "💡 如果遇到权限问题，可能需要重新登录系统后再启动服务"
}

main