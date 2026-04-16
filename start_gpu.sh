#!/bin/bash
# 北元化工物料相似度平台 - GPU 优化版启动脚本

echo "=================================================="
echo "  北元化工物料相似度平台 - GPU 优化版"
echo "  NVIDIA RTX 3060 12GB 加速"
echo "=================================================="

cd /home/baiyefeiyu/claude-workspace/complete_material_similarity_dev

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
echo "🚀 启动应用..."
venv/bin/python -m streamlit run src/main_enhanced.py --server.port=8501 --server.address=0.0.0.0 --server.headless=true --server.enableXsrfProtection=false
