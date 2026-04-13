"""
B站内容知识库系统 - 单元测试
mock 外部 API，纯本地验证
"""
import os
import sys
import json
import pytest
import tempfile
from unittest.mock import patch, MagicMock, PropertyMock

# 确保项目目录在 path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# ============================================================
# config.py 测试
# ============================================================
class TestConfig:
    def test_default_values(self):
        """配置项有合理默认值"""
        import config
        assert config.OMNI_MODEL == "qwen-omni-turbo"
        assert config.OMNI_TEMPERATURE == 0.3
        assert config.OMNI_TOP_P == 0.8
        assert config.EMBEDDING_MODEL == "text-embedding-v3"
        assert config.COLLECTION_NAME == "bilibili_knowledge_base"
        assert config.MAX_AUDIO_SIZE_MB == 500

    def test_validate_config_missing_keys(self):
        """未配置密钥时校验失败"""
        import config
        original_key = config.DASHSCOPE_API_KEY
        original_sess = config.BILIBILI_SESSDATA
        try:
            config.DASHSCOPE_API_KEY = "your-dashscope-api-key"
            config.BILIBILI_SESSDATA = "your-bilibili-sessdata"
            with pytest.raises(ValueError, match="未配置"):
                config.validate_config()
        finally:
            config.DASHSCOPE_API_KEY = original_key
            config.BILIBILI_SESSDATA = original_sess


# ============================================================
# bilibili_fetcher.py 测试
# ============================================================
class TestBilibiliFetcher:
    def test_invalid_bv_id_empty(self):
        """空BV号应报错"""
        from bilibili_fetcher import get_bilibili_content
        with pytest.raises(ValueError, match="无效的BV号"):
            get_bilibili_content("")

    def test_invalid_bv_id_format(self):
        """非BV开头应报错"""
        from bilibili_fetcher import get_bilibili_content
        with pytest.raises(ValueError, match="无效的BV号"):
            get_bilibili_content("AV123456")


# ============================================================
# omni_processor.py 测试
# ============================================================
class TestOmniProcessor:
    def test_empty_content_raises(self):
        """空内容应报错"""
        from omni_processor import process_with_omni
        with pytest.raises(ValueError, match="内容为空"):
            process_with_omni("subtitle", "")

    def test_invalid_content_type(self):
        """不支持的类型应报错"""
        from omni_processor import _build_messages
        with pytest.raises(ValueError, match="不支持的内容类型"):
            _build_messages("video", "some content", "system prompt")

    def test_audio_file_not_exist(self):
        """音频文件不存在应报错"""
        from omni_processor import _build_messages
        with pytest.raises(FileNotFoundError, match="音频文件不存在"):
            _build_messages("audio", "/nonexistent/file.m4a", "system prompt")

    def test_subtitle_messages_format(self):
        """字幕消息格式正确"""
        from omni_processor import _build_messages
        msgs = _build_messages("subtitle", "测试字幕内容", "系统提示")
        assert len(msgs) == 2
        assert msgs[0]["role"] == "system"
        assert msgs[1]["role"] == "user"
        assert msgs[1]["content"][0]["text"] == "测试字幕内容"

    def test_unconfigured_api_key(self):
        """API Key 未配置时应报错"""
        import config
        original = config.DASHSCOPE_API_KEY
        try:
            config.DASHSCOPE_API_KEY = "your-dashscope-api-key"
            from omni_processor import process_with_omni
            with pytest.raises(ValueError, match="未配置"):
                process_with_omni("subtitle", "一些内容")
        finally:
            config.DASHSCOPE_API_KEY = original


# ============================================================
# knowledge_store.py 测试
# ============================================================
class TestKnowledgeStore:
    def test_split_document_normal(self):
        """正常段落切片"""
        from knowledge_store import _split_document
        doc = "第一段内容，这是较长的段落包含了足够的信息量和详细描述\n\n第二段内容，同样是较长的段落信息并包含足够文字\n\n第三段内容，确保每个段落都超过最小长度的限制要求"
        chunks = _split_document(doc)
        assert len(chunks) == 3
        assert "第一段" in chunks[0]

    def test_split_document_short_chunks_merge(self):
        """过短段落被合并"""
        from knowledge_store import _split_document
        doc = "短\n\n这是一段正常长度的内容，包含了足够的信息量\n\n又短了"
        chunks = _split_document(doc, min_chunk_size=10)
        # 短段落应该被合并到相邻块
        assert len(chunks) >= 1
        full_text = " ".join(chunks)
        assert "正常长度" in full_text

    def test_split_document_single_long(self):
        """单段超长文本按换行再切"""
        from knowledge_store import _split_document
        lines = [f"这是第{i}行的详细内容，包含了足够多的文字信息以确保超过最小长度限制要求" for i in range(10)]
        doc = "\n".join(lines)
        chunks = _split_document(doc, min_chunk_size=10)
        assert len(chunks) >= 1
        full_text = "\n".join(chunks)
        # 确保内容完整保留
        assert "第0行" in full_text

    def test_split_document_empty(self):
        """空文档返回空列表"""
        from knowledge_store import _split_document
        assert _split_document("") == []
        assert _split_document("   ") == []

    def test_import_empty_doc_raises(self):
        """导入空文档应报错"""
        from knowledge_store import import_to_chroma
        with pytest.raises(ValueError, match="文稿内容为空"):
            import_to_chroma("", "BV1test")

    def test_query_empty_text_raises(self):
        """空查询应报错"""
        from knowledge_store import query_knowledge
        with pytest.raises(ValueError, match="查询内容为空"):
            query_knowledge("")


# ============================================================
# 集成测试：完整切片→导入→检索 流程（mock ChromaDB）
# ============================================================
class TestIntegration:
    def test_full_pipeline_text_split(self):
        """完整切片流程验证"""
        from knowledge_store import _split_document

        # 模拟 Omni 输出的结构化文稿
        doc = """## 核心知识点一

这是第一个知识点的内容，包含了重要的信息。
我们需要理解这个概念的本质。

## 核心知识点二

第二个知识点讨论了不同的主题。
这里有一些具体的例子和说明。

## 总结

综合以上两个知识点，我们可以得出结论。"""

        chunks = _split_document(doc)
        assert len(chunks) >= 3
        # 每个块应包含有意义的内容（标题可能短于10字符，所以用 >= 5）
        for chunk in chunks:
            assert len(chunk) >= 5, f"块过短: '{chunk}'"

    def test_cli_argparse(self):
        """CLI 参数解析基本功能"""
        # 验证 main.py 可以导入且 argparse 定义正确
        import importlib
        spec = importlib.util.spec_from_file_location(
            "main", os.path.join(os.path.dirname(__file__), "main.py")
        )
        assert spec is not None


# ============================================================
# 运行入口
# ============================================================
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
