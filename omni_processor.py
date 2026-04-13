"""
模块2：调用 Qwen-Omni API 处理内容
去冗余、知识点提炼、结构化输出
"""
import os
import logging
import dashscope
from dashscope import MultiModalConversation

import config

logger = logging.getLogger(__name__)


def process_with_omni(content_type: str, content: str) -> str:
    """
    调用 Qwen-Omni API 处理内容，返回结构化讲解文稿

    Args:
        content_type: 'subtitle' 或 'audio'
        content: 字幕文本(str) 或 音频文件路径(str)

    Returns:
        str: Omni 生成的结构化文稿

    Raises:
        RuntimeError: API 调用失败
        ValueError: 无效的内容类型或空内容
    """
    if not content:
        raise ValueError("内容为空，无法处理")

    # 确保 API key 已设置
    dashscope.api_key = config.DASHSCOPE_API_KEY
    if not dashscope.api_key or dashscope.api_key == "your-dashscope-api-key":
        raise ValueError("DASHSCOPE_API_KEY 未配置")

    logger.info(f"开始 Omni API 处理，内容类型: {content_type}")

    system_prompt = _build_system_prompt()
    messages = _build_messages(content_type, content, system_prompt)

    # 调用 Qwen-Omni API
    response = MultiModalConversation.call(
        model=config.OMNI_MODEL,
        messages=messages,
        temperature=config.OMNI_TEMPERATURE,
        top_p=config.OMNI_TOP_P,
    )

    if response.status_code == 200:
        result = _extract_text(response)
        logger.info(f"Omni 处理完成，输出长度: {len(result)} 字符")
        return result
    else:
        error_msg = getattr(response, "message", str(response))
        raise RuntimeError(f"Omni API 调用失败 (status={response.status_code}): {error_msg}")


def _build_system_prompt() -> str:
    """构建系统 Prompt"""
    return """你是一个专业的内容整理助手，任务是处理UP主的讲解内容：
1. 去除所有口误、语气词（如"那个""呃"）、重复内容；
2. 按逻辑分段，提炼核心知识点；
3. 保留UP主的核心观点，不添加额外信息。
请直接输出整理后的文稿，不要有其他说明。"""


def _build_messages(content_type: str, content: str, system_prompt: str) -> list:
    """根据内容类型构建消息列表"""
    if content_type == "subtitle":
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [{"text": content}]},
        ]
    elif content_type == "audio":
        abs_path = os.path.abspath(content)
        if not os.path.exists(abs_path):
            raise FileNotFoundError(f"音频文件不存在: {abs_path}")
        return [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"audio": f"file://{abs_path}"},
                    {"text": "请整理这段音频中的UP主讲解内容。"},
                ],
            },
        ]
    else:
        raise ValueError(f"不支持的内容类型: {content_type}")


def _extract_text(response) -> str:
    """从 API 响应中提取文本"""
    try:
        choices = response.output.choices
        if choices:
            msg = choices[0].message
            # 处理不同响应格式
            if hasattr(msg, "content"):
                content = msg.content
                if isinstance(content, list):
                    # 列表格式: [{"text": "..."}]
                    return content[0].get("text", "")
                elif isinstance(content, str):
                    return content
            if hasattr(msg, "text"):
                return msg.text
        return str(response.output)
    except (AttributeError, IndexError, KeyError) as e:
        raise RuntimeError(f"解析 API 响应失败: {e}")
