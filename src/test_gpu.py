#!/usr/bin/env python3
"""
GPU 状态测试脚本
验证 NVIDIA RTX 3060 是否正确配置并可用于深度学习
"""

import torch
import sys

def print_header(text):
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)

def test_cuda():
    """测试 CUDA 可用性"""
    print_header("CUDA 测试")

    print(f"✓ PyTorch 版本：{torch.__version__}")
    print(f"✓ CUDA 版本：{torch.version.cuda}")
    print(f"✓ cuDNN 版本：{torch.backends.cudnn.version()}")

    cuda_available = torch.cuda.is_available()
    print(f"\n{'✓' if cuda_available else '✗'} CUDA 可用：{cuda_available}")

    if not cuda_available:
        print("\n⚠ CUDA 不可用，请检查 NVIDIA 驱动和 Docker 配置")
        return False

    return True

def test_gpu_info():
    """显示 GPU 信息"""
    print_header("GPU 信息")

    device_count = torch.cuda.device_count()
    print(f"✓ 可用 GPU 数量：{device_count}")

    for i in range(device_count):
        props = torch.cuda.get_device_properties(i)
        print(f"\n  GPU {i}: {props.name}")
        print(f"    - 计算能力：{props.major}.{props.minor}")
        print(f"    - 总显存：{props.total_memory / 1024**3:.2f} GB")
        print(f"    - 多处理器数量：{props.multi_processor_count}")

        # 推荐配置
        if props.total_memory < 8 * 1024**3:
            print(f"    - 推荐 batch_size: 8-16")
        elif props.total_memory < 16 * 1024**3:
            print(f"    - 推荐 batch_size: 32-64")
        else:
            print(f"    - 推荐 batch_size: 64-128")

def test_memory():
    """测试显存分配"""
    print_header("显存测试")

    initial_allocated = torch.cuda.memory_allocated(0) / 1024**3
    initial_reserved = torch.cuda.memory_reserved(0) / 1024**3

    print(f"初始已分配显存：{initial_allocated:.2f} GB")
    print(f"初始已缓存显存：{initial_reserved:.2f} GB")

    # 分配一个测试张量
    test_tensor = torch.randn(1000, 1000).cuda()

    allocated = torch.cuda.memory_allocated(0) / 1024**3
    reserved = torch.cuda.memory_reserved(0) / 1024**3

    print(f"\n分配测试张量后:")
    print(f"  已分配显存：{allocated:.2f} GB")
    print(f"  已缓存显存：{reserved:.2f} GB")
    print(f"  测试张量大小：{test_tensor.element_size() * test_tensor.nelement() / 1024**2:.2f} MB")

    # 释放
    del test_tensor
    torch.cuda.empty_cache()

    final_allocated = torch.cuda.memory_allocated(0) / 1024**3
    print(f"\n释放后已分配显存：{final_allocated:.2f} GB")

def test_matrix_operation():
    """测试矩阵运算（相似度计算核心）"""
    print_header("矩阵运算测试")

    # 模拟 100 个 768 维向量的相似度计算
    batch_size = 100
    dim = 768

    print(f"测试：计算 {batch_size}x{batch_size} 余弦相似度矩阵")
    print(f"向量维度：{dim}")

    # 创建随机向量
    vectors = torch.randn(batch_size, dim).cuda()

    # 开始计时
    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)

    start.record()

    # 归一化
    normalized = torch.nn.functional.normalize(vectors, p=2, dim=1)
    # 矩阵乘法计算余弦相似度
    similarity_matrix = torch.mm(normalized, normalized.t())

    end.record()
    torch.cuda.synchronize()

    elapsed_time = start.elapsed_time(end)

    print(f"\n✓ 计算完成")
    print(f"  耗时：{elapsed_time:.2f} ms")
    print(f"  相似度矩阵形状：{similarity_matrix.shape}")
    print(f"  对角线值（自相似度）：{torch.diag(similarity_matrix)[:5].mean():.4f}")

    # 验证
    assert torch.allclose(torch.diag(similarity_matrix), torch.ones(batch_size).cuda(), atol=1e-5)
    print("✓ 验证通过")

def test_model_inference():
    """测试模型推理"""
    print_header("模型推理测试")

    try:
        from transformers import AutoTokenizer, AutoModel

        model_name = 'bert-base-chinese'
        print(f"加载模型：{model_name}")

        # 加载
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModel.from_pretrained(model_name).cuda()
        model.eval()

        # 模型信息
        num_params = sum(p.numel() for p in model.parameters())
        print(f"  参数量：{num_params / 1000**2:.1f}M")

        allocated = torch.cuda.memory_allocated(0) / 1024**3
        print(f"  加载后显存占用：{allocated:.2f} GB")

        # 推理测试
        texts = ["北元化工物料相似度测试", "这是一个测试文本"] * 16
        inputs = tokenizer(texts, padding=True, truncation=True, max_length=128, return_tensors="pt")
        inputs = {k: v.cuda() for k, v in inputs.items()}

        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)

        start.record()
        with torch.no_grad():
            outputs = model(**inputs)
        end.record()
        torch.cuda.synchronize()

        elapsed = start.elapsed_time(end)
        print(f"\n✓ 推理测试")
        print(f"  批次大小：{len(texts)}")
        print(f"  耗时：{elapsed:.2f} ms")
        print(f"  每样本：{elapsed/len(texts):.2f} ms")

        # 输出形状
        embeddings = outputs.last_hidden_state[:, 0, :]
        print(f"  嵌入向量形状：{embeddings.shape}")

        return True

    except ImportError:
        print("⚠ transformers 未安装，跳过模型测试")
        return False
    except Exception as e:
        print(f"⚠ 模型测试失败：{e}")
        return False

def get_recommendations():
    """获取优化建议"""
    print_header("优化建议")

    allocated = torch.cuda.memory_allocated(0) / 1024**3
    total = torch.cuda.get_device_properties(0).total_memory / 1024**3
    usage = allocated / total * 100

    print(f"当前显存使用率：{usage:.1f}%")
    print(f"可用显存：{total - allocated:.2f} GB")

    print("\n📋 推荐配置:")
    if total >= 12:
        print("  ✓ 使用 bert-base-chinese 或 text2vec-base-chinese")
        print("  ✓ batch_size = 32-64")
        print("  ✓ 可使用半精度 (FP16) 进一步提升速度")
    elif total >= 8:
        print("  ✓ 使用 bert-base-chinese")
        print("  ✓ batch_size = 16-32")
    else:
        print("  ⚠ 显存有限，建议使用小模型和 batch_size=8")

    print("\n🚀 性能提示:")
    print("  1. 首次运行会加载模型（约 10-30 秒）")
    print("  2. 后续计算会非常快（毫秒级）")
    print("  3. 批量计算比逐个计算快 10-100 倍")
    print("  4. 使用 nvidia-smi 监控 GPU 使用率")

def main():
    print_header("北元化工物料相似度平台 - GPU 测试")

    if not test_cuda():
        sys.exit(1)

    test_gpu_info()
    test_memory()
    test_matrix_operation()
    test_model_inference()
    get_recommendations()

    print_header("测试完成 ✓")
    print("\n✅ GPU 配置正确，可以开始使用物料相似度平台！\n")

if __name__ == "__main__":
    main()
