from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

API_KEY = "test-key"


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient]:
    # 测试用独立配置：mock 数据源 + 内存队列 worker
    import os

    os.environ["COLLECTOR_API_KEY"] = API_KEY
    os.environ["COLLECTOR_SOURCE"] = "mock"
    os.environ["COLLECTOR_DOWNLOAD_IMAGES"] = "true"

    # 清理上次失败运行可能遗留的调度计划，避免后台 scheduler 干扰（测试自包含）
    from sqlalchemy import text

    from app.core.config import Settings
    from app.db.session import create_engine, create_session_factory

    engine = create_engine(Settings())
    factory = create_session_factory(engine)
    async with factory() as s:
        await s.execute(text("TRUNCATE collect_schedule RESTART IDENTITY CASCADE"))
        await s.commit()
    await engine.dispose()

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac


def _auth_headers() -> dict[str, str]:
    return {"X-API-Key": API_KEY}


async def test_healthz_public(client: AsyncClient) -> None:
    resp = await client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_api_key_required(client: AsyncClient) -> None:
    resp = await client.get("/v1/notes")
    assert resp.status_code == 401


async def test_task_lifecycle_and_notes(client: AsyncClient) -> None:
    # 创建任务（mock 适配器：12 条笔记，每页 5 条 → 3 页）
    create = await client.post(
        "/v1/tasks",
        headers=_auth_headers(),
        json={
            "keyword": "家常菜",
            "sort_type": "general",
            "max_pages": 3,
            "download_images": True,
        },
    )
    assert create.status_code == 201, create.text
    task = create.json()
    task_id = task["id"]
    assert task["status"] == "queued"

    # 等待 worker 完成（轮询）
    for _ in range(50):
        detail = await client.get(f"/v1/tasks/{task_id}", headers=_auth_headers())
        assert detail.status_code == 200
        if detail.json()["status"] in ("completed", "failed", "cancelled"):
            break
        await asyncio.sleep(0.1)
    status = detail.json()["status"]
    assert status == "completed", detail.text
    assert detail.json()["total_found"] == 12

    # 笔记落库
    notes = await client.get("/v1/notes", headers=_auth_headers())
    assert notes.status_code == 200
    body = notes.json()
    assert body["total"] >= 12
    assert len(body["items"]) > 0
    first = body["items"][0]
    assert first["note_id"]
    assert first["title"]

    # 图片转存到 MinIO（mock 下载 → 真实 PUT）
    note_with_images = next((n for n in body["items"] if n["images"]), None)
    assert note_with_images is not None
    img = note_with_images["images"][0]
    assert img["object_url"], "图片应已转存到对象存储"
    assert img["object_key"].startswith("xhs/")

    # 按任务过滤
    filtered = await client.get(f"/v1/notes?task_id={task_id}", headers=_auth_headers())
    assert filtered.status_code == 200
    assert filtered.json()["total"] >= 12

    # 删除单条笔记（合规删除）
    note_id = first["note_id"]
    deleted = await client.delete(f"/v1/notes/{note_id}", headers=_auth_headers())
    assert deleted.status_code == 204
    after = await client.get("/v1/notes", headers=_auth_headers())
    assert after.json()["total"] == body["total"] - 1

    # 删除不存在的笔记 → 404
    missing = await client.delete("/v1/notes/not-exist", headers=_auth_headers())
    assert missing.status_code == 404


async def test_cancel_task(client: AsyncClient) -> None:
    create = await client.post(
        "/v1/tasks",
        headers=_auth_headers(),
        json={"keyword": "甜点", "max_pages": 3},
    )
    task_id = create.json()["id"]
    cancel = await client.post(f"/v1/tasks/{task_id}/cancel", headers=_auth_headers())
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"

    # 已结束任务不可再取消 → 409
    again = await client.post(f"/v1/tasks/{task_id}/cancel", headers=_auth_headers())
    assert again.status_code == 409


async def test_search_realtime(client: AsyncClient) -> None:
    """实时搜索：返回列表（含封面），不落库。"""
    resp = await client.get(
        "/v1/search?keyword=家常菜&page=1",
        headers=_auth_headers(),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 12
    assert body["has_more"] is True
    assert len(body["items"]) == 5
    first = body["items"][0]
    assert first["note_id"]
    assert first["cover_url"]

    # 翻页
    page2 = await client.get("/v1/search?keyword=家常菜&page=2", headers=_auth_headers())
    assert page2.status_code == 200
    assert page2.json()["items"][0]["note_id"] != first["note_id"]


async def test_fetch_materialize(client: AsyncClient) -> None:
    """收藏转存：拉详情 + 下载选中图片到 MinIO + 落库。"""
    # 一键收藏全部（mock 笔记 1：1 张图）
    all_resp = await client.post(
        "/v1/notes/fetch",
        headers=_auth_headers(),
        json={"note_id": "mock-家常菜-00"},
    )
    assert all_resp.status_code == 200, all_resp.text
    all_body = all_resp.json()
    assert all_body["note"]["note_id"] == "mock-家常菜-00"
    assert len(all_body["images"]) == 1
    assert all_body["images"][0]["object_url"]

    # 选中收藏（mock 笔记 11：3 张图，只选第 2 张）
    pick = await client.post(
        "/v1/notes/fetch",
        headers=_auth_headers(),
        json={"note_id": "mock-家常菜-11", "image_indices": [1]},
    )
    assert pick.status_code == 200, pick.text
    picked = pick.json()
    assert len(picked["images"]) == 1
    assert picked["images"][0]["index"] == 1
    assert picked["images"][0]["object_key"].startswith("xhs/favorite/")

    # 越界下标安全忽略
    safe = await client.post(
        "/v1/notes/fetch",
        headers=_auth_headers(),
        json={"note_id": "mock-家常菜-02", "image_indices": [0, 99]},
    )
    assert safe.status_code == 200
    assert len(safe.json()["images"]) == 1

    # 预览（不落库）
    preview = await client.get("/v1/notes/preview/mock-家常菜-00", headers=_auth_headers())
    assert preview.status_code == 200
    assert len(preview.json()["images"]) == 1


async def test_schedule_crud_and_trigger(client: AsyncClient) -> None:
    """定时计划：创建/列表/手动触发/删除。"""
    create = await client.post(
        "/v1/schedules",
        headers=_auth_headers(),
        json={
            "keyword": "家常菜",
            "max_pages": 1,
            "interval_minutes": 1440,
            "enabled": True,
        },
    )
    assert create.status_code == 201, create.text
    sid = create.json()["id"]
    assert create.json()["enabled"] is True

    listed = await client.get("/v1/schedules", headers=_auth_headers())
    assert listed.status_code == 200
    assert any(s["id"] == sid for s in listed.json())

    # 手动触发 → 创建采集任务
    trigger = await client.post(f"/v1/schedules/{sid}/trigger", headers=_auth_headers())
    assert trigger.status_code == 200, trigger.text
    assert trigger.json()["triggered"] is True
    assert trigger.json()["task_id"]

    # 等待任务完成（验证调度创建的采集正常）
    task_id = trigger.json()["task_id"]
    for _ in range(50):
        detail = await client.get(f"/v1/tasks/{task_id}", headers=_auth_headers())
        if detail.json()["status"] in ("completed", "failed", "cancelled"):
            break
        await asyncio.sleep(0.1)
    assert detail.json()["status"] == "completed"

    # 删除计划
    deleted = await client.delete(f"/v1/schedules/{sid}", headers=_auth_headers())
    assert deleted.status_code == 204
    after = await client.get("/v1/schedules", headers=_auth_headers())
    assert all(s["id"] != sid for s in after.json())


async def test_scheduler_auto_tick(client: AsyncClient) -> None:
    """自动调度：tick 到期自动创建任务；未到期不重复触发。"""
    from sqlalchemy import text

    from app.core.config import Settings
    from app.db.session import create_engine, create_session_factory

    create = await client.post(
        "/v1/schedules",
        headers=_auth_headers(),
        json={"keyword": "家常菜", "max_pages": 1, "interval_minutes": 10},
    )
    sid = create.json()["id"]

    scheduler = app.state.scheduler

    # 确定性触发一次 tick（新计划 last_run_at 为空 → 到期）
    await scheduler._tick()
    await asyncio.sleep(0.3)  # 等 worker 消费

    engine = create_engine(Settings())
    factory = create_session_factory(engine)
    async with factory() as s:
        rows = (
            await s.execute(
                text("SELECT id, created_by FROM collect_task WHERE created_by = :cb"),
                {"cb": f"schedule:{sid}"},
            )
        ).all()
        assert len(rows) == 1
    await engine.dispose()

    # 再次 tick：last_run_at 已更新，未到期 → 不重复创建
    await scheduler._tick()
    await asyncio.sleep(0.2)
    engine = create_engine(Settings())
    factory = create_session_factory(engine)
    async with factory() as s:
        n = (
            await s.execute(
                text("SELECT count(*) FROM collect_task WHERE created_by = :cb"),
                {"cb": f"schedule:{sid}"},
            )
        ).scalar()
        assert n == 1
    await engine.dispose()

    # 清理
    await client.delete(f"/v1/schedules/{sid}", headers=_auth_headers())
