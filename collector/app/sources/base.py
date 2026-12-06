from __future__ import annotations

import re
from abc import ABC, abstractmethod
from datetime import datetime

from pydantic import BaseModel

# 小红书 #话题 标签（如 #美食、#今日份快乐#），清洗时剔除
_HASHTAG_RE = re.compile(r"#[\w\u4e00-\u9fff]+#?", re.UNICODE)


def clean_note_text(text: str) -> str:
    """过滤笔记文本中的 #话题 标签并清理多余空行。

    规则：
    - 去除「#话题名」与「#话题名#」；
    - 合并行首行尾空白，压缩连续空行为至多两行。
    """
    if not text:
        return text
    text = _HASHTAG_RE.sub("", text)
    text = re.sub(r"[ \t]*\n[ \t]*", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class SourceNote(BaseModel):
    """标准化笔记（详情）。"""

    note_id: str
    title: str = ""
    desc: str = ""
    author_id: str | None = None
    author_nickname: str | None = None
    author_avatar: str | None = None
    follower_count: int | None = None
    publish_time: datetime | None = None
    like_count: int | None = None
    collect_count: int | None = None
    comment_count: int | None = None
    note_url: str | None = None
    images: list[str] = []
    raw: dict = {}


class SourceNoteSummary(BaseModel):
    """标准化笔记（搜索结果列表项）。"""

    note_id: str
    title: str = ""
    author_nickname: str | None = None
    cover_url: str | None = None
    like_count: int | None = None


class SearchResult(BaseModel):
    notes: list[SourceNoteSummary]
    total: int | None = None
    next_page_available: bool = False
    # 数据源分页会话标识（如小红书 search_id），翻页时原样回传
    search_id: str | None = None


class XHSDataSource(ABC):
    """数据源适配器抽象：切换数据源（商业 API / 开源爬虫 / 浏览器侧）只需新增实现。"""

    name: str = "base"

    @abstractmethod
    async def search_notes(
        self,
        keyword: str,
        page: int,
        sort_type: str = "general",
        note_type: str = "普通笔记",
        time_filter: str = "",
        search_id: str | None = None,
    ) -> SearchResult:
        """按关键词搜索笔记，返回标准化列表与翻页信息。"""

    @abstractmethod
    async def get_note_detail(self, note_id: str) -> SourceNote:
        """按笔记 ID 拉取标准化详情。"""

    @abstractmethod
    async def download_image(self, url: str) -> bytes:
        """下载图片二进制内容。"""
