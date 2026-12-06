from __future__ import annotations

# 没命中具体领域、但像在问自己的记录时，只挂只读工具。
_LOOKUP_WORDS = ("哪些", "多少", "找", "查一下", "有没有", "什么时候", "我的")

_GROUPS: tuple[tuple[tuple[str, ...], frozenset[str]], ...] = (
    (("待办", "提醒", "记得"), frozenset({"create_todo", "get_todos"})),
    (
        ("日记", "这周", "上周", "昨天", "记录"),
        frozenset({"get_journal_entries", "get_journal_stats", "list_records", "search_knowledge"}),
    ),
    (("菜谱", "编织", "钩织", "收藏"), frozenset({"list_records", "search_knowledge"})),
    (
        ("之前", "上次", "上传", "聊过", "聊天", "文件", "那张"),
        frozenset({"search_chats", "search_files"}),
    ),
)

_EXPORT_WORDS = (
    "导出",
    "下载",
    "存成",
    "生成文件",
    "pdf",
    "csv",
    "xlsx",
    "excel",
    "markdown",
    "表格",
)

_LOOKUP_TOOLS = frozenset(
    {
        "search_knowledge",
        "list_records",
        "get_todos",
        "get_journal_entries",
        "search_chats",
        "search_files",
    }
)

_XHS_WORDS = ("小红书", "种草")
_WEB_WORDS = ("新闻", "天气", "价格", "最新", "现在", "官网", "公开资料", "网上", "联网", "全网")
_EXPLICIT_WEB_WORDS = ("官网", "公开资料", "网上", "联网", "全网")
_PRIVATE_ANCHORS = ("我的", "之前记过", "待办", "日记")
_DOMAIN_LOOKUP_TOOLS = frozenset({"list_records", "search_knowledge"})


def select_tool_names(message: str, *, web_search_available: bool = True) -> set[str]:
    """按这句话决定挂哪些工具。闲聊返回空集，避免每次把全部工具说明送给模型。"""
    text = message.strip()
    names: set[str] = set()
    # 「喝够水」中间隔了字，不能只认连续的「喝水」。
    if any(word in text for word in ("喝水", "饮水", "毫升", "水量")) or (
        "水" in text and any(word in text for word in ("喝", "饮"))
    ):
        names.update({"log_water", "get_water_stats"})
    for words, tools in _GROUPS:
        if any(word in text for word in words):
            names.update(tools)
    if any(word in text.lower() for word in _EXPORT_WORDS):
        names.add("export_file")

    has_private_anchor = any(word in text for word in _PRIVATE_ANCHORS)
    wants_xhs = any(word in text for word in _XHS_WORDS) or (
        "笔记" in text and not has_private_anchor
    )
    wants_web = any(word in text for word in _WEB_WORDS)
    if wants_xhs:
        names.add("search_xhs")
        # 「小红书最近有什么」只应走小红书；明确同时说网上、官网等才并行查公开网页。
        wants_web = wants_web and any(word in text for word in _EXPLICIT_WEB_WORDS)
    if wants_web and web_search_available:
        names.add("web_search")

    # 「钩织」等领域词过去默认指个人收藏；明确说网上/小红书时，不再误挂私人检索。
    if (wants_xhs or wants_web) and not has_private_anchor:
        names.difference_update(_DOMAIN_LOOKUP_TOOLS)
    if names:
        return names
    if wants_xhs or wants_web:
        return set()
    if any(word in text for word in _LOOKUP_WORDS):
        return set(_LOOKUP_TOOLS)
    return set()
