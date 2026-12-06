"""AI 知识库的检索与隐私边界测试。

这里刻意不打真实模型：Agent 循环依赖外部服务，跑起来慢且会被限流。
真正需要守住的是「哪些数据可以进入模型上下文」，那部分全在工具层，可以直接测。
"""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from pydantic import SecretStr

from app.main import app
from app.services.ai.indexing import journal_search_source, sweep_until_clean
from app.services.ai.retrieval.fts import FtsRetriever
from app.services.ai.tokenize import tokenize
from app.services.ai.tools import registry
from app.services.ai.tools.base import ToolContext, ToolError


def _ctx(session, user_id: str) -> ToolContext:
    return ToolContext(
        user_id=uuid.UUID(user_id),
        session=session,
        redis=app.state.redis,
        settings=app.state.settings,
        timezone="Asia/Shanghai",
    )


async def _seed(user: dict) -> str:
    client: AsyncClient = user["client"]
    headers = user["headers"]
    today = "2026-08-21"

    diary = await client.post(
        "/api/v1/journal/diary",
        headers=headers,
        json={
            "record_date": today,
            "title": "玉渊潭拍樱花",
            "mood": "good",
            "content": "带着新买的定焦镜头去公园拍樱花，光圈开到最大很好看。",
        },
    )
    assert diary.status_code == 201, diary.text

    body = await client.put(
        f"/api/v1/journal/body/{today}",
        headers=headers,
        json={"period": True, "flow": "medium", "pain": "severe", "symptoms": ["腹痛", "腰酸"]},
    )
    assert body.status_code == 200, body.text

    async with app.state.session_factory() as session:
        await sweep_until_clean(session)
    return today


def test_tokenize_splits_chinese():
    tokens = tokenize("带着新买的定焦镜头去公园拍樱花")
    assert "樱花" in tokens.split()
    # 索引侧和查询侧共用这个函数，切不出词就等于永远搜不到
    assert len(tokens.split()) > 3


def test_sensitive_journal_never_enters_search_text():
    class Fake:
        kind = "period"
        title = "经期中"
        summary = "流量中 · 严重 · 腹痛"
        payload = {"pain": "severe", "symptoms": ["腹痛"]}

    assert journal_search_source(Fake()) == ""

    Fake.kind = "diary"
    assert "腹痛" in journal_search_source(Fake())


async def test_search_knowledge_finds_diary_and_skips_period(user: dict):
    await _seed(user)

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])

        hits = await FtsRetriever(session).search(ctx.user_id, "樱花")
        assert any(h.source == "journal" and "樱花" in h.title for h in hits)

        # 经期记录的症状文本绝不能被检索到
        assert await FtsRetriever(session).search(ctx.user_id, "腰酸") == []

        result = await registry.get("search_knowledge").handler(ctx, {"query": "樱花"})
        assert result["hits"]
        assert all(hit.get("kind") != "period" for hit in result["hits"])


async def test_list_records_enumerates_without_keyword_match(user: dict):
    """清点类问题不能依赖字面命中。

    真实数据里踩过这个坑：用户问「我记录过哪些钩织项目」，正文写的是「勾针」「挂件」，
    search_knowledge 搜「钩织」一无所获，模型据此断言「你没有任何记录」——答案是错的。
    """
    client: AsyncClient = user["client"]
    headers = user["headers"]

    created = await client.post(
        "/api/v1/crochet/projects",
        headers=headers,
        json={"name": "茉莉花挂件", "description": "苏苏姐家四股棉，勾针 2.0", "tags": ["挂件"]},
    )
    assert created.status_code == 201, created.text

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])

        # 前提：类目名本身搜不到，这正是需要枚举工具的原因
        assert await FtsRetriever(session).search(ctx.user_id, "钩织") == []

        result = await registry.get("list_records").handler(ctx, {"source": "crochet"})
        assert result["total"] == 1
        assert result["items"][0]["name"] == "茉莉花挂件"

        # 敏感日记不能从枚举口子漏出来
        await _seed(user)
        journal = await registry.get("list_records").handler(ctx, {"source": "journal"})
        assert {item["kind"] for item in journal["items"]}.isdisjoint({"period", "intimacy"})


async def test_empty_search_does_not_invite_negative_claim(user: dict):
    """搜不到时给模型的提示必须阻止它下「你没有任何记录」的结论。"""
    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        result = await registry.get("search_knowledge").handler(ctx, {"query": "根本不存在的词"})

    assert result["hits"] == []
    assert "list_records" in result["note"]


async def test_journal_entries_exclude_sensitive_kinds(user: dict):
    await _seed(user)

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        handler = registry.get("get_journal_entries").handler

        result = await handler(ctx, {"start_date": "2026-08-01", "end_date": "2026-08-31"})
        kinds = {entry["kind"] for entry in result["entries"]}
        assert "diary" in kinds
        assert not kinds & {"period", "intimacy"}

        # 显式点名敏感类型时必须报错，而不是悄悄返回空列表
        with pytest.raises(ToolError):
            await handler(ctx, {"kind": "period"})


async def test_journal_stats_gives_counts_without_detail(user: dict):
    await _seed(user)

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        result = await registry.get("get_journal_stats").handler(
            ctx, {"start_date": "2026-08-01", "end_date": "2026-08-31"}
        )

    period = next(row for row in result["by_kind"] if row["kind"] == "period")
    assert period["count"] == 1
    assert period["detail_available"] is False
    # 聚合结果里不允许出现任何原文字段
    assert "腹痛" not in str(result)


async def test_range_guard_rejects_huge_window(user: dict):
    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        with pytest.raises(ToolError):
            await registry.get("get_water_stats").handler(
                ctx, {"start_date": "2000-01-01", "end_date": "2026-08-21"}
            )


async def test_write_tool_only_proposes(user: dict):
    """写工具必须停在「提议」，不能自己落库。"""
    client: AsyncClient = user["client"]

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        action = await registry.get("create_todo").handler(
            ctx, {"title": "买猫粮", "due_date": "2026-08-22"}
        )

    assert action.tool == "create_todo"
    before = await client.get("/api/v1/todos", headers=user["headers"])
    assert all(t["title"] != "买猫粮" for t in before.json())


async def test_transcript_keeps_the_turn(user: dict):
    """聊天原文写入数据库后，重新打开仍在。"""
    from app.services.ai.transcript import TranscriptStore

    uid = uuid.UUID(user["user_id"])
    async with app.state.session_factory() as session:
        store = TranscriptStore(session)
        conversation = await store.open(uid, None)
        await store.append_turn(
            conversation,
            user_text="明天提醒我买线",
            assistant_text="好，我记下了。",
            user_blocks={"attachments": [{"kind": "image", "url": "http://example/a.webp"}]},
            model="glm-4-flash",
        )
        await session.commit()
        conversation_id = conversation.id

    async with app.state.session_factory() as session:
        messages = await TranscriptStore(session).public_messages(uid, conversation_id)

    assert [item["content"] for item in messages] == ["明天提醒我买线", "好，我记下了。"]
    assert messages[0]["attachments"][0]["kind"] == "image"


def test_smalltalk_sends_no_tools():
    from app.services.ai.tool_router import select_tool_names

    assert select_tool_names("你好，用一句话打个招呼") == set()
    assert select_tool_names("我今天喝够水了吗？") == {"log_water", "get_water_stats"}
    assert "get_water_stats" not in select_tool_names("今天吃水果了吗")
    assert select_tool_names("我还有哪些待办没做完？") == {"create_todo", "get_todos"}
    assert "log_water" not in select_tool_names("我还有哪些待办没做完？")
    assert select_tool_names("把待办导出成 pdf") == {"create_todo", "get_todos", "export_file"}
    assert "search_files" not in select_tool_names("存成 markdown")


def test_search_tool_routing():
    from app.services.ai.tool_router import select_tool_names

    assert select_tool_names("去小红书找钩织教程") == {"search_xhs"}
    assert select_tool_names("看看最近有什么种草笔记") == {"search_xhs"}
    assert select_tool_names("看看最近流行的笔记") == {"search_xhs"}
    assert select_tool_names("查一下今天的新闻和天气") == {"web_search"}
    assert select_tool_names("这个品牌现在官网价格多少") == {"web_search"}
    assert select_tool_names("网上和小红书上都看看最近流行的钩织") == {
        "web_search",
        "search_xhs",
    }
    assert "web_search" not in select_tool_names("我之前记过什么日记？")
    assert "search_xhs" not in select_tool_names("我还有哪些待办？")
    assert select_tool_names("查一下今天的新闻", web_search_available=False) == set()


async def test_web_search_sends_summary_only_and_handles_empty(user: dict, monkeypatch):
    import json

    import httpx

    from app.services.ai.tools import search_tools

    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"results": []})

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(
        search_tools.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        ctx.settings = ctx.settings.model_copy(deep=True)
        ctx.settings.ai.api_key = SecretStr("search-key")
        ctx.user_message = "帮我看看今天北京天气"
        result = await registry.get("web_search").handler(ctx, {"query": "北京天气"})

    assert result == []
    body = json.loads(requests[0].content)
    assert body["need_content"] is False
    assert body["ori_question"] == "帮我看看今天北京天气"
    assert requests[0].headers["Authorization"] == "Bearer search-key"


async def test_web_search_429_is_tool_error(user: dict, monkeypatch):
    import httpx

    from app.services.ai.tools import search_tools

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(429, json={}))
    monkeypatch.setattr(
        search_tools.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        ctx.settings = ctx.settings.model_copy(deep=True)
        ctx.settings.ai.api_key = SecretStr("search-key")
        with pytest.raises(ToolError, match="请求过多"):
            await registry.get("web_search").handler(ctx, {"query": "今日新闻"})


async def test_search_xhs_uses_search_without_fetch(user: dict, monkeypatch):
    from app.services.ai.tools import search_tools

    calls: list[tuple[str, int]] = []

    class FakeXhsService:
        def __init__(self, settings):
            pass

        async def search(self, keyword: str, page: int = 1):
            calls.append((keyword, page))
            return {
                "items": [
                    {
                        "note_id": "note-1",
                        "title": "钩织花朵教程",
                        "author_nickname": "织友",
                        "cover_url": "https://example.com/cover.jpg",
                        "like_count": 88,
                        "desc": "不应返回的大段正文",
                    }
                ]
            }

        async def fetch(self, *args, **kwargs):
            pytest.fail("只读搜索不应调用 fetch")

        async def close(self):
            pass

    monkeypatch.setattr(search_tools, "XhsService", FakeXhsService)
    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        result = await registry.get("search_xhs").handler(ctx, {"keyword": "钩织花朵"})

    assert calls == [("钩织花朵", 1)]
    assert result[0]["note_id"] == "note-1"
    assert "desc" not in result[0]


def test_runtime_exposes_business_tools():
    from app.services.ai.runtime import build_tools
    from app.services.ai.skills import extra_instructions

    names = {tool.name for tool in build_tools()}
    assert "export_file" in names
    assert {"search_knowledge", "search_chats", "search_files", "create_todo"} <= names
    assert "毫升" in extra_instructions("今天喝水够了吗")
    assert extra_instructions("你好") == ""


async def test_search_chats_finds_saved_turn(user: dict):
    from app.services.ai.transcript import TranscriptStore

    uid = uuid.UUID(user["user_id"])
    async with app.state.session_factory() as session:
        store = TranscriptStore(session)
        conversation = await store.open(uid, None)
        await store.append_turn(
            conversation,
            user_text="玉渊潭的樱花很好看",
            assistant_text="听起来不错。",
            user_blocks={},
            model=None,
        )
        await session.commit()
        ctx = _ctx(session, user["user_id"])
        result = await registry.get("search_chats").handler(ctx, {"query": "樱花"})

    assert result["hits"]
    assert "樱花" in result["hits"][0]["snippet"]

    async with app.state.session_factory() as session:
        ctx = _ctx(session, user["user_id"])
        conversation_id = uuid.UUID(result["hits"][0]["conversation_id"])
        await TranscriptStore(session).clear(uid, conversation_id)
        await session.commit()
        hidden = await registry.get("search_chats").handler(ctx, {"query": "樱花"})
    assert hidden["hits"] == []


async def test_confirmed_write_is_stored(user: dict):
    """确认卡的 token 必须进 Redis，否则前端点确认会 404。"""
    from app.services.ai.actions import PendingActionStore
    from app.services.ai.runtime import TurnDeps, build_tools

    tool = next(item for item in build_tools() if item.name == "create_todo")
    params = tool.function.__annotations__["arguments"]
    async with app.state.session_factory() as session:
        deps = TurnDeps(tool_ctx=_ctx(session, user["user_id"]))
        ctx = type("Ctx", (), {"deps": deps})()
        await tool.function(ctx, params(title="买猫粮"))
        action = deps.actions[0]
        stored = await PendingActionStore(app.state.redis).take(
            uuid.UUID(user["user_id"]), action.token
        )
        assert stored.tool == "create_todo"
        assert stored.arguments["title"] == "买猫粮"


def test_thinking_disabled_even_with_tools():
    """思维链默认必须关，带工具时也一样。

    对照实验结论：开与关的工具调用准确率都是 27/27，但首字延迟差 16 倍
    （0.32s vs 5.23s）。另外「不传 thinking 字段」会落到服务端默认值（开），
    所以必须显式下发 disabled，不能靠省略。
    """
    from app.core.config import AISettings
    from app.services.ai.client import ZhipuClient

    client = ZhipuClient(AISettings(api_key=SecretStr("k")))
    tools = registry.schemas()

    with_tools = client._payload([], tools=tools, stream=True, model=None)
    assert with_tools["thinking"] == {"type": "disabled"}
    assert with_tools["tool_choice"] == "auto"

    without_tools = client._payload([], tools=None, stream=True, model=None)
    assert without_tools["thinking"] == {"type": "disabled"}
    assert "tools" not in without_tools

    opted_in = ZhipuClient(AISettings(api_key=SecretStr("k"), enable_thinking=True))
    assert "thinking" not in opted_in._payload([], tools=tools, stream=True, model=None)


async def test_ai_status_endpoint(user: dict):
    client: AsyncClient = user["client"]
    response = await client.get("/api/v1/ai/status", headers=user["headers"])
    assert response.status_code == 200
    payload = response.json()
    assert "search_knowledge" in payload["tools"]
    assert "create_todo" in payload["tools"]
