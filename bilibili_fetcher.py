"""
模块1：B站视频内容获取
优先获取内嵌字幕，无字幕则提取音频流
"""
import os
import logging
import requests
from bilibili_api import video, Credential

import config

logger = logging.getLogger(__name__)


def _get_credential():
    """构建B站认证凭据"""
    if not config.BILIBILI_SESSDATA:
        raise ValueError("BILIBILI_SESSDATA 未配置，无法访问B站API")
    return Credential(sessdata=config.BILIBILI_SESSDATA)


def get_bilibili_content(bv_id: str) -> tuple:
    """
    输入BV号，返回 (content_type, content)
    - content_type: 'subtitle' 或 'audio'
    - content: 字幕文本(str) 或 音频文件路径(str)

    Raises:
        RuntimeError: 获取内容失败
        ValueError: BV号无效
    """
    if not bv_id or not bv_id.startswith("BV"):
        raise ValueError(f"无效的BV号: {bv_id}，必须以 BV 开头")

    logger.info(f"开始获取B站内容: {bv_id}")

    # 1. 优先尝试获取内嵌字幕（最快路径）
    subtitle_text = _try_get_subtitle(bv_id)
    if subtitle_text:
        logger.info(f"成功获取字幕，长度: {len(subtitle_text)} 字符")
        return "subtitle", subtitle_text

    # 2. 无字幕则提取音频流
    audio_path = _try_get_audio(bv_id)
    if audio_path:
        logger.info(f"成功获取音频: {audio_path}")
        return "audio", audio_path

    raise RuntimeError(f"无法获取B站内容: {bv_id}（无字幕且音频提取失败）")


def _try_get_subtitle(bv_id: str) -> str | None:
    """尝试获取视频字幕，返回字幕文本或 None"""
    try:
        cred = _get_credential()
        v = video.Video(bvid=bv_id, credential=cred)
        subtitle_info = v.get_subtitle()
        subtitle_list = subtitle_info.get("subtitles", [])

        if not subtitle_list:
            logger.info(f"视频 {bv_id} 无内嵌字幕")
            return None

        # 取第一个字幕（通常是UP主原字幕）
        subtitle_url = subtitle_list[0]["subtitle_url"]
        # 补全协议头
        if subtitle_url.startswith("//"):
            url = f"https:{subtitle_url}"
        elif subtitle_url.startswith("/"):
            url = f"https://api.bilibili.com{subtitle_url}"
        else:
            url = subtitle_url

        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        subtitle_json = resp.json()

        # 拼接字幕文本，去除时间戳
        body = subtitle_json.get("body", [])
        if not body:
            return None

        subtitle_text = "\n".join([item.get("content", "") for item in body])
        return subtitle_text if subtitle_text.strip() else None

    except Exception as e:
        logger.warning(f"获取字幕失败: {e}")
        return None


def _try_get_audio(bv_id: str) -> str | None:
    """尝试提取音频流，返回本地文件路径或 None"""
    try:
        cred = _get_credential()
        v = video.Video(bvid=bv_id, credential=cred)
        play_info = v.get_playinfo()

        dash_info = play_info.get("dash", {})
        audio_streams = dash_info.get("audio", [])

        if not audio_streams:
            logger.warning(f"视频 {bv_id} 无可用音频流")
            return None

        # 取最高质量的音频流
        audio_url = audio_streams[0].get("baseUrl") or audio_streams[0].get("base_url")
        if not audio_url:
            return None

        # 检查音频大小（通过 Content-Length）
        head_resp = requests.head(audio_url, timeout=10)
        content_length = int(head_resp.headers.get("Content-Length", 0))
        size_mb = content_length / (1024 * 1024)
        if size_mb > config.MAX_AUDIO_SIZE_MB:
            raise RuntimeError(
                f"音频文件过大: {size_mb:.1f}MB > {config.MAX_AUDIO_SIZE_MB}MB 限制"
            )

        # 下载音频到本地
        audio_path = os.path.abspath(f"temp_{bv_id}.m4a")
        logger.info(f"下载音频到: {audio_path} ({size_mb:.1f}MB)")

        resp = requests.get(audio_url, timeout=300, stream=True)
        resp.raise_for_status()
        with open(audio_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        return audio_path

    except Exception as e:
        logger.warning(f"获取音频失败: {e}")
        return None
