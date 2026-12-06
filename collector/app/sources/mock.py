from __future__ import annotations

import hashlib
import struct
import zlib
from datetime import UTC, datetime, timedelta

from app.sources.base import (
    SearchResult,
    SourceNote,
    SourceNoteSummary,
    XHSDataSource,
    clean_note_text,
)

# 1x1 透明 PNG（用于 mock 图片下载，避免依赖外网）
_TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63fcffff3f030005fe02fea72c4b740000000049454e44ae426082"
)


def _png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """生成纯色 PNG（mock 图片内容）。"""
    r, g, b = rgb
    raw = b"".join(b"\x00" + (bytes([r, g, b]) * width) for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    deflate = zlib.compress(raw)
    chunk = lambda ctype: lambda data: (
        ctype + struct.pack(">I", len(data)) + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    )
    return b"".join(
        [
            b"\x89PNG\r\n\x1a\n",
            chunk(b"IHDR")(ihdr),
            chunk(b"IDAT")(deflate),
            chunk(b"IEND")(b""),
        ]
    )


class MockAdapter(XHSDataSource):
    """开发/演示用适配器：生成确定性假数据，跑通全链路（不依赖外网与任何平台）。"""

    name = "mock"

    def __init__(self, page_size: int = 5, max_notes: int = 12) -> None:
        self.page_size = page_size
        self.max_notes = max_notes

    def _make_notes(self, keyword: str) -> list[SourceNoteSummary]:
        notes: list[SourceNoteSummary] = []
        for i in range(self.max_notes):
            notes.append(
                SourceNoteSummary(
                    note_id=f"mock-{keyword}-{i:02d}".replace(" ", "-"),
                    title=f"{keyword} 灵感笔记 {i + 1}",
                    author_nickname=f"博主{i % 4 + 1}",
                    cover_url=f"mock://cover/{keyword}-{i:02d}.png".replace(" ", "-"),
                    like_count=50 + i * 17,
                )
            )
        return notes

    async def search_notes(
        self,
        keyword: str,
        page: int,
        sort_type: str = "general",
        note_type: str = "普通笔记",
        time_filter: str = "",
        search_id: str | None = None,
    ) -> SearchResult:
        all_notes = self._make_notes(keyword)
        start = (page - 1) * self.page_size
        chunk = all_notes[start : start + self.page_size]
        return SearchResult(
            notes=chunk,
            total=len(all_notes),
            next_page_available=start + self.page_size < len(all_notes),
        )

    async def get_note_detail(self, note_id: str) -> SourceNote:
        keyword = note_id.replace("mock-", "", 1).rsplit("-", 1)[0].replace("-", " ")
        idx = int(note_id.rsplit("-", 1)[1])
        published = datetime.now(UTC) - timedelta(days=idx % 30, hours=idx)
        return SourceNote(
            note_id=note_id,
            title=clean_note_text(f"{keyword} 灵感笔记 {idx + 1} #钩织 #手工"),
            desc=clean_note_text(
                f"这是关于「{keyword}」的第 {idx + 1} 篇示例笔记，用于演示采集链路。\n"
                "图片为本地生成的占位图。\n#教程分享 #手作日常 #灵感收藏"
            ),
            author_id=f"author-{idx % 4 + 1}",
            author_nickname=f"博主{idx % 4 + 1}",
            author_avatar=f"mock://avatar/{idx % 4 + 1}.png",
            follower_count=1000 + idx * 137,
            publish_time=published,
            like_count=50 + idx * 17,
            collect_count=20 + idx * 9,
            comment_count=3 + idx,
            note_url=f"https://www.xiaohongshu.com/explore/{note_id}",
            images=[f"mock://image/{note_id}/{i}.png" for i in range(1 + (idx % 3))],
            raw={"source": "mock", "note_id": note_id, "keyword": keyword},
        )

    async def download_image(self, url: str) -> bytes:
        digest = hashlib.sha256(url.encode()).digest()
        rgb = (digest[0], digest[1], digest[2])
        # 以 URL 稳定派生尺寸（10x10..13x13），内容确定可复现
        w = 10 + digest[3] % 4
        return _png(w, w, rgb)


if __name__ == "__main__":  # pragma: no cover
    print(_TINY_PNG[:8])
