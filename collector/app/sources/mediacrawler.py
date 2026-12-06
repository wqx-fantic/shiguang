from __future__ import annotations

from app.core.errors import AppError
from app.sources.base import SearchResult, SourceNote, XHSDataSource


class MediaCrawlerAdapter(XHSDataSource):
    """开源爬虫适配器（MediaCrawler / LittleCrawler）——接入占位。

    MediaCrawler 以独立容器/CLI 运行（关键词搜索 + 详情 + 评论），
    与采集服务的对接方式（二选一）：

    1. 采集服务调用其产物：MediaCrawler 配置输出 JSON / 数据库，
       本适配器定时/按任务读取产物文件并转换为 SourceNote；
    2. 采集服务通过其对外服务接口调度（需 MediaCrawler 侧提供 HTTP 接口）。

    注意：
    - MediaCrawler 为非商业学习许可，生产化前需解决授权；
    - 需扫码登录态、Cookie 维护与代理池，风控维护成本高（见调研文档 §4.2 / §8）。

    当前未部署 MediaCrawler，直接调用将返回 503。
    """

    name = "mediacrawler"

    def __init__(self, base_dir: str = "", worker_url: str = "") -> None:
        self.base_dir = base_dir
        self.worker_url = worker_url

    async def search_notes(
        self,
        keyword: str,
        page: int,
        sort_type: str = "general",
        note_type: str = "普通笔记",
        time_filter: str = "",
        search_id: str | None = None,
    ) -> SearchResult:
        raise AppError(
            "SOURCE_NOT_DEPLOYED",
            "MediaCrawler 适配器尚未部署：请先启动 MediaCrawler 并配置输出路径后重试",
            status=503,
        )

    async def get_note_detail(self, note_id: str) -> SourceNote:
        raise AppError(
            "SOURCE_NOT_DEPLOYED",
            "MediaCrawler 适配器尚未部署",
            status=503,
        )

    async def download_image(self, url: str) -> bytes:
        raise AppError("SOURCE_NOT_DEPLOYED", "MediaCrawler 适配器尚未部署", status=503)
