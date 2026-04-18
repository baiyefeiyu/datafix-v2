#!/bin/bash
# 北元化工物料相似度平台 - GPU 优化版启动脚本

cd /home/baiyefeiyu/claude-workspace/complete_material_similarity_dev

# 从配置文件读取端口
CONFIG_FILE="config/system_config.yaml"
if [ -f "$CONFIG_FILE" ]; then
    PORT=$(grep "port:" "$CONFIG_FILE" | awk '{print $2}' | tr -d '"')
fi
PORT=${PORT:-8501}

# 激活虚拟环境
source venv/bin/activate

# 设置 GPU 环境变量
export CUDA_VISIBLE_DEVICES=0
export PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:512

# 检查 GPU 状态
echo ""
echo "🔍 检查 GPU 状态..."
venv/bin/python -c "import torch; print(f'GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"CPU\"}')"

# 启动 Streamlit 应用
echo ""
echo "🚀 启动应用（端口: $PORT）..."
venv/bin/python -m streamlit run src/main_enhanced.py --server.port=$PORT --server.address=0.0.0.0 --server.headless=true --server.enableXsrfProtection=false
