from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

# jieba 首次调用会构建前缀词典（约 40MB 常驻），所以延迟到真正用到时再加载，
# 让不开 AI 的部署不用为此付内存。
_jieba: Any = None

_PUNCT = re.compile(r"[\s\u3000-\u303f\uff00-\uffef!-/:-@\[-`{-~]+")
_MAX_CHARS = 8000


def _load() -> Any:
    global _jieba
    if _jieba is None:
        import jieba

        jieba.setLogLevel("ERROR")
        _jieba = jieba
    return _jieba


def tokenize(text: str) -> str:
    """切成空格分隔的词串，供 to_tsvector('simple', ...) 建索引。

    索引侧和查询侧必须用同一个函数，否则切法不一致就永远匹配不上。
    """
    if not text:
        return ""
    cleaned = _PUNCT.sub(" ", text[:_MAX_CHARS]).strip()
    if not cleaned:
        return ""
    words = [w for w in _load().cut_for_search(cleaned) if w.strip()]
    return " ".join(words)


@lru_cache(maxsize=512)
def to_tsquery_input(query: str) -> str:
    """把用户问句转成 websearch_to_tsquery 能吃的空格分隔词串。

    用 websearch 语法是因为它对空 query、孤立操作符等脏输入自带容错，
    不会像 to_tsquery 那样直接抛语法错误。
    """
    return tokenize(query)
