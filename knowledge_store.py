"""
模块3：ChromaDB 向量知识库
文档切片、向量存储、语义检索
"""
import logging
import chromadb
from chromadb.utils import embedding_functions

import config

logger = logging.getLogger(__name__)

# 模块级缓存，避免重复初始化
_client = None
_collection = None


def _get_client() -> chromadb.PersistentClient:
    """获取 ChromaDB 持久化客户端（单例）"""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=config.CHROMA_PERSIST_DIR)
    return _client


def _get_embedding_fn():
    """获取通义千问 Embedding 函数"""
    return embedding_functions.DashScopeEmbeddingFunction(
        api_key=config.DASHSCOPE_API_KEY,
        model_name=config.EMBEDDING_MODEL,
    )


def _get_collection():
    """获取或创建 ChromaDB 集合（单例）"""
    global _collection
    if _collection is None:
        client = _get_client()
        embedding_fn = _get_embedding_fn()
        _collection = client.get_or_create_collection(
            name=config.COLLECTION_NAME,
            embedding_function=embedding_fn,
            metadata={"description": "B站UP主讲解知识库"},
        )
    return _collection


def import_to_chroma(doc_text: str, bv_id: str, collection_name: str | None = None):
    """
    将整理后的文稿导入 ChromaDB

    Args:
        doc_text: 结构化文稿文本
        bv_id: B站视频BV号，用作文档元数据
        collection_name: 可选集合名（默认使用配置值）
    """
    if not doc_text or not doc_text.strip():
        raise ValueError("文稿内容为空，无法导入")

    global _collection
    # 如果指定了不同的集合名，重置缓存
    if collection_name and collection_name != config.COLLECTION_NAME:
        config.COLLECTION_NAME = collection_name
        _collection = None

    collection = _get_collection()

    # 文档切片（按段落切，保留上下文）
    doc_chunks = _split_document(doc_text)
    if not doc_chunks:
        raise ValueError("切片后文档为空")

    chunk_ids = [f"{bv_id}_chunk_{i}" for i in range(len(doc_chunks))]
    metadatas = [{"bv_id": bv_id, "chunk_index": i} for i in range(len(doc_chunks))]

    # 检查并删除已存在的同 BV 号文档（避免重复导入）
    existing = collection.get(where={"bv_id": bv_id})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
        logger.info(f"删除已存在的 {len(existing['ids'])} 个旧文档片段")

    # 写入知识库
    collection.add(
        documents=doc_chunks,
        ids=chunk_ids,
        metadatas=metadatas,
    )
    logger.info(f"成功导入 {len(doc_chunks)} 个文档片段到知识库 (BV号: {bv_id})")
    return len(doc_chunks)


def query_knowledge(query_text: str, n_results: int = 5) -> list[dict]:
    """
    语义检索知识库

    Args:
        query_text: 查询文本
        n_results: 返回结果数量

    Returns:
        list[dict]: [{"text": "...", "bv_id": "...", "distance": 0.123, "chunk_index": 0}]
    """
    if not query_text or not query_text.strip():
        raise ValueError("查询内容为空")

    collection = _get_collection()

    # 检查集合是否为空
    if collection.count() == 0:
        logger.warning("知识库为空，请先导入文档")
        return []

    results = collection.query(
        query_texts=[query_text],
        n_results=min(n_results, collection.count()),
    )

    # 格式化结果
    formatted = []
    if results["documents"] and results["documents"][0]:
        for i, doc in enumerate(results["documents"][0]):
            item = {
                "text": doc,
                "bv_id": results["metadatas"][0][i].get("bv_id", "unknown"),
                "chunk_index": results["metadatas"][0][i].get("chunk_index", -1),
                "distance": results["distances"][0][i] if results["distances"] else None,
            }
            formatted.append(item)

    return formatted


def list_imported() -> list[dict]:
    """列出已导入的所有视频（按BV号去重）"""
    collection = _get_collection()
    all_docs = collection.get()
    bv_set = {}
    for meta in all_docs["metadatas"]:
        bv = meta.get("bv_id", "unknown")
        if bv not in bv_set:
            bv_set[bv] = {"bv_id": bv, "chunk_count": 0}
        bv_set[bv]["chunk_count"] += 1
    return list(bv_set.values())


def _split_document(doc_text: str, min_chunk_size: int = 20) -> list[str]:
    """
    文档切片策略：按段落切，过短的段落合并到下一个块
    """
    # 先按双换行切
    raw_chunks = doc_text.split("\n\n")
    # 过滤空段落
    chunks = [c.strip() for c in raw_chunks if c.strip()]

    # 如果只有1个块且太长，按单换行再切
    if len(chunks) == 1 and len(chunks[0]) > 2000:
        chunks = [c.strip() for c in chunks[0].split("\n") if c.strip()]

    # 合并过短的块到下一个块（而非合并到一个 buffer）
    merged = []
    i = 0
    while i < len(chunks):
        chunk = chunks[i]
        # 如果当前块太短，合并到下一块
        if len(chunk) < min_chunk_size and i + 1 < len(chunks):
            chunks[i + 1] = chunk + "\n" + chunks[i + 1]
            i += 1
            continue
        # 如果是最后一块且太短，合并到前一块
        if len(chunk) < min_chunk_size and merged:
            merged[-1] += "\n" + chunk
            i += 1
            continue
        merged.append(chunk)
        i += 1

    return merged
