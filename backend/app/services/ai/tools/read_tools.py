from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, or_, select

from app.models import (
    AiConversation,
    AiFile,
    AiMessage,
    CrochetProject,
    JournalRecord,
    Recipe,
    Todo,
    WaterEntry,
)
from app.services.ai.retrieval.base import (
    SOURCE_CROCHET,
    SOURCE_JOURNAL,
    SOURCE_RECIPE,
    SOURCE_TODO,
)
from app.services.ai.retrieval.fts import FtsRetriever
from app.services.ai.tools.base import (
    MAX_TOOL_RESULT_ITEMS,
    SENSITIVE_JOURNAL_KINDS,
    ToolContext,
    ToolError,
    date_param,
    integer_param,
    object_schema,
    registry,
    string_param,
)

ALL_SOURCES = [SOURCE_JOURNAL, SOURCE_RECIPE, SOURCE_CROCHET, SOURCE_TODO]

# 区间查询的最大跨度，挡住「统计过去十年」这类会拖垮小机器的请求
MAX_RANGE_DAYS = 366


def _range(ctx: ToolContext, args: dict[str, Any]) -> tuple[date, date]:
    end = ctx.parse_day(args.get("end_date"))
    start = ctx.parse_day(args.get("start_date"), default=end - timedelta(days=29))
    if start > end:
        start, end = end, start
    if (end - start).days > MAX_RANGE_DAYS:
        raise ToolError(f"时间跨度不能超过 {MAX_RANGE_DAYS} 天，请缩小范围后重试")
    return start, end


@registry.register(
    "search_knowledge",
    "在用户的个人知识库里做全文检索，覆盖日记、菜谱、编织项目和待办。"
    "当用户问「我之前记过什么」「找一下关于 X 的记录」这类问题时使用。",
    object_schema(
        {
            "query": string_param("检索关键词，用用户原话里的名词即可"),
            "sources": {
                "type": "array",
                "items": {"type": "string", "enum": ALL_SOURCES},
                "description": "限定检索范围，不传则全部检索",
            },
            "limit": integer_param("返回条数，默认 8", minimum=1, maximum=20),
        },
        required=["query"],
    ),
)
async def search_knowledge(ctx: ToolContext, args: dict[str, Any]) -> Any:
    query = (args.get("query") or "").strip()
    if not query:
        raise ToolError("query 不能为空")
    limit = min(int(args.get("limit") or 8), MAX_TOOL_RESULT_ITEMS)
    sources = args.get("sources") or None
    if sources and not set(sources) <= set(ALL_SOURCES):
        raise ToolError(f"sources 只能取 {ALL_SOURCES}")

    hits = await FtsRetriever(ctx.session).search(
        ctx.user_id, query, sources=sources, limit=limit
    )
    if not hits:
        # 只说明"这组关键词没命中"，不能让模型据此断言某个类目为空——
        # 全文检索是字面匹配，用户说的"钩织"未必出现在正文里
        return {
            "hits": [],
            "note": (
                "这组关键词没有字面命中，不代表用户没有相关记录。"
                "不要断言「你没有任何记录」，请改用 list_records 列出该类目的实际条目，"
                "或换用户可能写在正文里的词再检索一次。"
            ),
        }
    return {"hits": [hit.to_payload() for hit in hits]}


@registry.register(
    "list_records",
    "按类目直接列出用户记录，不做关键词匹配。"
    "问「我记录过哪些菜谱／编织项目」「我一共存了多少东西」这类要求清点、罗列的问题时用这个，"
    "不要用 search_knowledge——检索是字面匹配，类目名本身通常不出现在正文里。",
    object_schema(
        {
            "source": string_param(
                "类目：recipe 菜谱 / crochet 编织项目 / todo 待办 / journal 日记",
                enum=ALL_SOURCES,
            ),
            "limit": integer_param("返回条数，默认 20", minimum=1, maximum=20),
        },
        required=["source"],
    ),
)
async def list_records(ctx: ToolContext, args: dict[str, Any]) -> Any:
    source = args.get("source")
    if source not in ALL_SOURCES:
        raise ToolError(f"source 只能取 {ALL_SOURCES}")
    limit = min(int(args.get("limit") or MAX_TOOL_RESULT_ITEMS), MAX_TOOL_RESULT_ITEMS)

    model = {
        SOURCE_TODO: Todo,
        SOURCE_JOURNAL: JournalRecord,
        SOURCE_CROCHET: CrochetProject,
        SOURCE_RECIPE: Recipe,
    }[source]

    where = [model.user_id == ctx.user_id, model.deleted_at.is_(None)]
    if source == SOURCE_JOURNAL:
        where.append(JournalRecord.kind.notin_(tuple(SENSITIVE_JOURNAL_KINDS)))

    # 总数单独查：条目被 limit 截断时，模型仍要能说准"一共有多少条"
    total = await ctx.session.scalar(select(func.count()).select_from(model).where(*where))
    rows = list(
        (
            await ctx.session.scalars(
                select(model).where(*where).order_by(model.created_at.desc()).limit(limit)
            )
        ).all()
    )

    def describe(row: Any) -> dict[str, Any]:
        if source == SOURCE_JOURNAL:
            return {"id": str(row.id), "date": row.record_date.isoformat(),
                    "kind": row.kind, "title": row.title, "summary": row.summary}
        if source == SOURCE_TODO:
            return {"id": str(row.id), "title": row.title,
                    "due_date": row.due_date.isoformat(), "done": row.done}
        item = {
            "id": str(row.id),
            "name": row.name,
            "description": (row.description or "")[:200],
        }
        if source == SOURCE_CROCHET:
            item["status"] = row.status
            item["tags"] = row.tags or []
        return item

    return {
        "source": source,
        "total": total or 0,
        "returned": len(rows),
        "items": [describe(r) for r in rows],
    }


@registry.register(
    "get_journal_entries",
    "按日期区间列出用户的记录（日记、喝水、待办等）。"
    "问「上周都记了什么」「昨天写了什么日记」时使用。经期与亲密记录不会出现在结果里。",
    object_schema(
        {
            "start_date": date_param("起始日期，默认为结束日期前 29 天"),
            "end_date": date_param("结束日期，默认今天"),
            "kind": string_param("限定类型：diary / water / todo", enum=["diary", "water", "todo"]),
            "limit": integer_param("返回条数，默认 20", minimum=1, maximum=20),
        }
    ),
)
async def get_journal_entries(ctx: ToolContext, args: dict[str, Any]) -> Any:
    start, end = _range(ctx, args)
    limit = min(int(args.get("limit") or MAX_TOOL_RESULT_ITEMS), MAX_TOOL_RESULT_ITEMS)

    stmt = (
        select(JournalRecord)
        .where(
            JournalRecord.user_id == ctx.user_id,
            JournalRecord.deleted_at.is_(None),
            JournalRecord.record_date >= start,
            JournalRecord.record_date <= end,
            JournalRecord.kind.notin_(tuple(SENSITIVE_JOURNAL_KINDS)),
        )
        .order_by(JournalRecord.record_date.desc())
        .limit(limit)
    )
    if kind := args.get("kind"):
        if kind in SENSITIVE_JOURNAL_KINDS:
            raise ToolError("经期与亲密记录不提供逐条查询，请改用 get_journal_stats 看统计口径")
        stmt = stmt.where(JournalRecord.kind == kind)

    records = list((await ctx.session.scalars(stmt)).all())
    return {
        "range": {"start": start.isoformat(), "end": end.isoformat()},
        "entries": [
            {
                "id": str(r.id),
                "date": r.record_date.isoformat(),
                "kind": r.kind,
                "title": r.title,
                "summary": r.summary,
            }
            for r in records
        ],
    }


@registry.register(
    "get_journal_stats",
    "统计记录条数。这是查询经期、亲密记录的唯一途径——只返回次数与日期跨度等聚合值，"
    "不会返回任何原文细节。",
    object_schema(
        {
            "start_date": date_param("起始日期，默认为结束日期前 89 天"),
            "end_date": date_param("结束日期，默认今天"),
        }
    ),
)
async def get_journal_stats(ctx: ToolContext, args: dict[str, Any]) -> Any:
    end = ctx.parse_day(args.get("end_date"))
    start = ctx.parse_day(args.get("start_date"), default=end - timedelta(days=89))
    if start > end:
        start, end = end, start
    if (end - start).days > MAX_RANGE_DAYS:
        raise ToolError(f"时间跨度不能超过 {MAX_RANGE_DAYS} 天")

    stmt = (
        select(
            JournalRecord.kind,
            func.count().label("count"),
            func.min(JournalRecord.record_date).label("first_day"),
            func.max(JournalRecord.record_date).label("last_day"),
        )
        .where(
            JournalRecord.user_id == ctx.user_id,
            JournalRecord.deleted_at.is_(None),
            JournalRecord.record_date >= start,
            JournalRecord.record_date <= end,
        )
        .group_by(JournalRecord.kind)
    )
    rows = (await ctx.session.execute(stmt)).all()
    return {
        "range": {"start": start.isoformat(), "end": end.isoformat()},
        "by_kind": [
            {
                "kind": kind,
                "count": count,
                "first_day": first_day.isoformat() if first_day else None,
                "last_day": last_day.isoformat() if last_day else None,
                # 敏感类型明确标注，防止模型顺口去追问细节
                "detail_available": kind not in SENSITIVE_JOURNAL_KINDS,
            }
            for kind, count, first_day, last_day in rows
        ],
        "note": "period 与 intimacy 仅提供计数，禁止向用户推测或编造未列出的细节",
    }


@registry.register(
    "get_water_stats",
    "查询饮水量。返回区间总量、日均以及每天明细。",
    object_schema(
        {
            "start_date": date_param("起始日期，默认为结束日期前 6 天"),
            "end_date": date_param("结束日期，默认今天"),
        }
    ),
)
async def get_water_stats(ctx: ToolContext, args: dict[str, Any]) -> Any:
    end = ctx.parse_day(args.get("end_date"))
    start = ctx.parse_day(args.get("start_date"), default=end - timedelta(days=6))
    if start > end:
        start, end = end, start
    if (end - start).days > MAX_RANGE_DAYS:
        raise ToolError(f"时间跨度不能超过 {MAX_RANGE_DAYS} 天")

    # recorded_at 是 timestamptz，必须按用户时区折算成本地日期再分组，
    # 否则凌晨前后的记录会归错天
    local_day = func.date(func.timezone(ctx.timezone, WaterEntry.recorded_at))
    stmt = (
        select(local_day.label("day"), func.sum(WaterEntry.amount_ml).label("total"))
        .where(
            WaterEntry.user_id == ctx.user_id,
            WaterEntry.deleted_at.is_(None),
            local_day >= start,
            local_day <= end,
        )
        .group_by(local_day)
        .order_by(local_day)
    )
    rows = (await ctx.session.execute(stmt)).all()
    daily = [{"date": day.isoformat(), "total_ml": int(total)} for day, total in rows]
    total_ml = sum(d["total_ml"] for d in daily)
    days = (end - start).days + 1
    return {
        "range": {"start": start.isoformat(), "end": end.isoformat()},
        "total_ml": total_ml,
        "avg_ml_per_day": round(total_ml / days) if days else 0,
        "daily": daily[-MAX_TOOL_RESULT_ITEMS:],
    }


@registry.register(
    "get_todos",
    "查询待办事项，可按完成状态和截止日期过滤。问「还有什么没做」「今天要干嘛」时使用。",
    object_schema(
        {
            "status": string_param(
                "过滤状态：pending 未完成 / done 已完成 / all 全部，默认 pending",
                enum=["pending", "done", "all"],
            ),
            "start_date": date_param("截止日期下界，默认不限"),
            "end_date": date_param("截止日期上界，默认不限"),
            "limit": integer_param("返回条数，默认 20", minimum=1, maximum=20),
        }
    ),
)
async def get_todos(ctx: ToolContext, args: dict[str, Any]) -> Any:
    limit = min(int(args.get("limit") or MAX_TOOL_RESULT_ITEMS), MAX_TOOL_RESULT_ITEMS)
    stmt = (
        select(Todo)
        .where(Todo.user_id == ctx.user_id, Todo.deleted_at.is_(None))
        .order_by(Todo.due_date.asc())
        .limit(limit)
    )
    status = args.get("status") or "pending"
    if status == "pending":
        stmt = stmt.where(Todo.done.is_(False))
    elif status == "done":
        stmt = stmt.where(Todo.done.is_(True))

    if raw_start := args.get("start_date"):
        stmt = stmt.where(Todo.due_date >= ctx.parse_day(raw_start))
    if raw_end := args.get("end_date"):
        stmt = stmt.where(Todo.due_date <= ctx.parse_day(raw_end))

    todos = list((await ctx.session.scalars(stmt)).all())
    return {
        "today": ctx.today.isoformat(),
        "todos": [
            {
                "id": str(t.id),
                "title": t.title,
                "due_date": t.due_date.isoformat(),
                "done": t.done,
                "priority": t.priority,
                "tag": t.tag,
                "note": t.note,
            }
            for t in todos
        ],
    }


def _message_snippet(row: AiMessage) -> str:
    blocks = row.blocks or {}
    text = (
        row.content.strip()
        or str(blocks.get("caption") or "").strip()
        or str(blocks.get("file_note") or "").strip()
    )
    return text[:160]


def _like_tokens(query: str) -> list[str]:
    from app.services.ai.tokenize import tokenize

    tokens = [part for part in tokenize(query).split() if part]
    chosen = tokens[:5] or [query.strip()]
    escaped: list[str] = []
    for token in chosen:
        escaped.append(token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_"))
    return escaped


@registry.register(
    "search_chats",
    "在用户以往的助手对话里检索原文。问「我之前跟你说过什么」「上次聊的那个」时使用。"
    "只搜当前用户自己的会话。",
    object_schema(
        {
            "query": string_param("要找的关键词"),
            "limit": integer_param("返回条数，默认 8", minimum=1, maximum=20),
        },
        required=["query"],
    ),
)
async def search_chats(ctx: ToolContext, args: dict[str, Any]) -> Any:
    query = (args.get("query") or "").strip()
    if not query:
        raise ToolError("query 不能为空")
    limit = min(int(args.get("limit") or 8), MAX_TOOL_RESULT_ITEMS)
    stmt = (
        select(AiMessage)
        .join(AiConversation, AiConversation.id == AiMessage.conversation_id)
        .where(AiMessage.user_id == ctx.user_id, AiConversation.deleted_at.is_(None))
    )
    for token in _like_tokens(query):
        pattern = f"%{token}%"
        stmt = stmt.where(
            or_(
                AiMessage.content.ilike(pattern, escape="\\"),
                AiMessage.blocks["caption"].astext.ilike(pattern, escape="\\"),
                AiMessage.blocks["file_note"].astext.ilike(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(AiMessage.created_at.desc()).limit(limit)
    rows = list((await ctx.session.scalars(stmt)).all())
    return {
        "hits": [
            {
                "conversation_id": str(row.conversation_id),
                "role": row.role,
                "snippet": _message_snippet(row),
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@registry.register(
    "search_files",
    "在用户上传给助手的图片和文件里检索文件名或已抽出的文本。",
    object_schema(
        {
            "query": string_param("文件名或正文里的词"),
            "limit": integer_param("返回条数，默认 8", minimum=1, maximum=20),
        },
        required=["query"],
    ),
)
async def search_files(ctx: ToolContext, args: dict[str, Any]) -> Any:
    query = (args.get("query") or "").strip()
    if not query:
        raise ToolError("query 不能为空")
    limit = min(int(args.get("limit") or 8), MAX_TOOL_RESULT_ITEMS)
    stmt = select(AiFile).where(AiFile.user_id == ctx.user_id, AiFile.status == "ready")
    for token in _like_tokens(query):
        pattern = f"%{token}%"
        stmt = stmt.where(
            or_(
                AiFile.filename.ilike(pattern, escape="\\"),
                AiFile.extracted_text.ilike(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(AiFile.created_at.desc()).limit(limit)
    rows = list((await ctx.session.scalars(stmt)).all())
    return {
        "hits": [
            {
                "file_id": str(row.id),
                "filename": row.filename,
                "kind": row.kind,
                "snippet": (row.extracted_text or row.filename)[:160],
            }
            for row in rows
        ]
    }
