from __future__ import annotations

import re

# 小红书 #话题 标签（如 #美食、#今日份快乐#），落库前剔除
_HASHTAG_RE = re.compile(r"#[\w\u4e00-\u9fff]+#?", re.UNICODE)


def clean_hashtags(text: str) -> str:
    """过滤 #话题 标签并清理多余空行，用于小红书素材落库。"""
    if not text:
        return text
    text = _HASHTAG_RE.sub("", text)
    text = re.sub(r"[ \t]*\n[ \t]*", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
