"""
集中管理配置：从 .env 加载 API 密钥、默认参数
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ---- API 密钥 ----
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
BILIBILI_SESSDATA = os.getenv("BILIBILI_SESSDATA", "")

# ---- Qwen-Omni API 参数 ----
OMNI_MODEL = os.getenv("OMNI_MODEL", "qwen-omni-turbo")
OMNI_TEMPERATURE = float(os.getenv("OMNI_TEMPERATURE", "0.3"))
OMNI_TOP_P = float(os.getenv("OMNI_TOP_P", "0.8"))
OMNI_PENALTY_SCORE = float(os.getenv("OMNI_PENALTY_SCORE", "1.0"))

# ---- Embedding 参数 ----
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")

# ---- ChromaDB 参数 ----
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "bilibili_knowledge_base")

# ---- 日志级别 ----
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# ---- 音频大小限制（MB）----
MAX_AUDIO_SIZE_MB = int(os.getenv("MAX_AUDIO_SIZE_MB", "500"))


def validate_config():
    """启动时校验必要配置，缺失则抛出明确错误"""
    errors = []
    if not DASHSCOPE_API_KEY or DASHSCOPE_API_KEY == "your-dashscope-api-key":
        errors.append("DASHSCOPE_API_KEY 未配置，请在 .env 中填入有效密钥")
    if not BILIBILI_SESSDATA or BILIBILI_SESSDATA == "your-bilibili-sessdata":
        errors.append("BILIBILI_SESSDATA 未配置，请在 .env 中填入有效值")
    if errors:
        raise ValueError("\n".join(errors))
    return True
