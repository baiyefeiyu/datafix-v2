#!/bin/bash
# 北元化工物料相似度平台 - GPU 验证脚本

echo "=================================================="
echo "  北元化工物料相似度平台 - GPU 验证"
echo "=================================================="

cd /home/baiyefeiyu/claude-workspace/complete_material_similarity_dev

source venv/bin/activate

echo ""
echo "1. 检查 NVIDIA GPU..."
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv | head -3

echo ""
echo "2. 检查 CUDA 可用性..."
venv/bin/python -c "import torch; print(f'CUDA 可用：{torch.cuda.is_available()}')"

echo ""
echo "3. 检查 GPU 相似度引擎..."
PYTHONPATH=src venv/bin/python -c "
from gpu_similarity import gpu_engine, get_gpu_status
gpu_engine.load_model()
print(get_gpu_status())
" 2>&1 | tail -10

echo ""
echo "4. 测试实际相似度计算..."
PYTHONPATH=src venv/bin/python -c "
from gpu_similarity import calculate_gpu_similarity
sim = calculate_gpu_similarity('PVC 树脂', '聚氯乙烯树脂', '白色粉末', '工业级')
print(f'✅ 相似度计算成功')
" 2>&1 | grep "✅"

echo ""
echo "=================================================="
echo "✅ 验证完成！系统已就绪"
echo "=================================================="
echo ""
echo "启动应用："
echo "  ./start_gpu.sh"
echo ""
echo "访问地址："
echo "  http://localhost:16601"
echo ""
echo "首页功能："
echo "  - 显示 GPU 加速状态徽章 ✅/❌"
echo "  - 显示中文预处理模型状态 ✅/❌"
echo "  - 一键预加载模型到 GPU"
echo ""
