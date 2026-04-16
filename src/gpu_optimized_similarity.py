"""
GPU 优化的相似度计算模块
针对 NVIDIA RTX 3060 12GB 进行优化
"""
import torch
from transformers import AutoTokenizer, AutoModel
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
import jieba
import re

# ==================== GPU 配置 ====================
def get_device():
    """获取最佳可用设备"""
    if torch.cuda.is_available():
        device = torch.device('cuda')
        print(f"✓ 使用 GPU: {torch.cuda.get_device_name(0)}")
        print(f"  - CUDA 版本：{torch.version.cuda}")
        print(f"  - 可用显存：{torch.cuda.get_device_properties(0).total_memory / 1024**3:.2f} GB")
        return device
    else:
        print("⚠ CUDA 不可用，使用 CPU")
        return torch.device('cpu')


# 全局设备
DEVICE = get_device()

# ==================== 模型懒加载 ====================
class ModelManager:
    """模型管理器 - 单例模式，延迟加载"""
    _instance = None
    _tokenizer = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def load_model(self, model_name='bert-base-chinese'):
        """加载模型到 GPU"""
        if self._model is None:
            print(f"📥 加载模型：{model_name}")
            self._tokenizer = AutoTokenizer.from_pretrained(model_name)
            self._model = AutoModel.from_pretrained(model_name)
            self._model = self._model.to(DEVICE)
            self._model.eval()
            print(f"✓ 模型已加载到 {DEVICE}")
        return self._tokenizer, self._model

    @property
    def tokenizer(self):
        if self._tokenizer is None:
            self.load_model()
        return self._tokenizer

    @property
    def model(self):
        if self._model is None:
            self.load_model()
        return self._model


# 全局模型管理器
model_manager = ModelManager()


# ==================== 文本预处理 ====================
def preprocess_text(text):
    """文本预处理函数"""
    if text is None or text == '':
        return ''

    text = str(text)

    # 处理数字与单位之间的多余点号
    text = re.sub(r'(\d)\.+(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)
    text = re.sub(r'(\d)\.{2,}(?=(mm|cm|m|kg|g|L|mL)(?:\s|$|[^\d]))', r'\1', text)

    # 中文分词
    words = jieba.lcut(text)

    # 去除停用词
    stopwords = {'的', '和', '与', '及', '在', '是', '有', '为', '中', '等', '之', '上', '下', '内', '外',
                 ' ', '', '-', '_', '—', '－', ' '}
    filtered_words = [word.strip() for word in words if word.strip() not in stopwords]

    return ' '.join(filtered_words)


# ==================== GPU 批量编码 ====================
@torch.no_grad()
def encode_texts_batch(texts, batch_size=32):
    """
    批量编码文本到 GPU

    Args:
        texts: 文本列表
        batch_size: 批次大小，根据 RTX 3060 12GB 显存调整

    Returns:
        embeddings: numpy 数组 [len(texts), 768]
    """
    tokenizer = model_manager.tokenizer
    model = model_manager.model

    all_embeddings = []

    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i:i + batch_size]

        # 编码
        inputs = tokenizer(
            batch_texts,
            padding=True,
            truncation=True,
            max_length=128,
            return_tensors="pt"
        ).to(DEVICE)

        # 获取 [CLS] 嵌入
        outputs = model(**inputs)
        cls_embeddings = outputs.last_hidden_state[:, 0, :]  # [batch, 768]

        # CPU numpy 用于后续计算
        all_embeddings.append(cls_embeddings.cpu().numpy())

    return np.vstack(all_embeddings)


# ==================== 相似度计算 ====================
def calculate_semantic_similarity_gpu(desc_a, desc_b, name_a, name_b):
    """
    GPU 加速的语义相似度计算
    使用 RTX 3060 12GB 进行加速
    """
    try:
        # 组合文本
        text_a = f"{name_a} {desc_a}" if name_a and desc_a else (name_a or desc_a or "")
        text_b = f"{name_b} {desc_b}" if name_b and desc_b else (name_b or desc_b or "")

        texts = [text_a, text_b]
        embeddings = encode_texts_batch(texts, batch_size=32)

        # 计算余弦相似度
        similarity = cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]
        return float(similarity)

    except Exception as e:
        print(f"⚠ GPU 相似度计算失败：{e}")
        return 0.0


def calculate_batch_similarity_gpu(data, use_column='物料长描述', name_column='物料名称'):
    """
    批量计算所有物料之间的相似度

    Args:
        data: pandas DataFrame
        use_column: 描述列名
        name_column: 名称列名

    Returns:
        similarity_matrix: 相似度矩阵
    """
    # 准备文本
    texts = []
    for _, row in data.iterrows():
        desc = row.get(use_column, '')
        name = row.get(name_column, '')
        text = f"{name} {desc}" if name and desc else (name or desc or "")
        texts.append(text)

    # 批量编码
    print(f"📊 编码 {len(texts)} 个物料...")
    embeddings = encode_texts_batch(texts, batch_size=32)

    # 计算相似度矩阵
    print("🔢 计算相似度矩阵...")
    similarity_matrix = cosine_similarity(embeddings)

    return similarity_matrix


# ==================== 初始化检查 ====================
def check_gpu_status():
    """检查 GPU 状态并返回报告"""
    report = []
    report.append("=" * 50)
    report.append("GPU 状态检查")
    report.append("=" * 50)

    report.append(f"PyTorch 版本：{torch.__version__}")
    report.append(f"CUDA 可用：{torch.cuda.is_available()}")

    if torch.cuda.is_available():
        report.append(f"GPU 设备：{torch.cuda.get_device_name(0)}")
        report.append(f"CUDA 版本：{torch.version.cuda}")
        total_mem = torch.cuda.get_device_properties(0).total_memory / 1024**3
        report.append(f"总显存：{total_mem:.2f} GB")

        if total_mem < 8:
            report.append("⚠ 显存较小，建议使用较小的 batch_size (16)")
        elif total_mem < 16:
            report.append("✓ 显存充足，建议使用 batch_size=32")
        else:
            report.append("✓ 显存充裕，建议使用 batch_size=64 或更高")

        # 当前显存使用
        allocated = torch.cuda.memory_allocated(0) / 1024**3
        cached = torch.cuda.memory_reserved(0) / 1024**3
        report.append(f"已分配显存：{allocated:.2f} GB")
        report.append(f"已缓存显存：{cached:.2f} GB")

    report.append("=" * 50)
    return "\n".join(report)
