from __future__ import annotations

from datetime import UTC, date, datetime

import httpx
from httpx import AsyncClient


async def test_auth_flow(user: dict) -> None:
    client: AsyncClient = user["client"]

    login = await client.post(
        "/api/v1/auth/login",
        json={"phone": user["phone"], "password": user["password"]},
    )
    assert login.status_code == 200
    login_data = login.json()
    assert login_data["user"]["phone"] == user["phone"]

    me = await client.get("/api/v1/users/me", headers=user["headers"])
    assert me.status_code == 200
    me_data = me.json()
    assert me_data["preferences"]["bottom_tab_ids"] == [
        "home",
        "journal",
        "inspiration",
    ]

    refreshed = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_data["tokens"]["refresh_token"]},
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    logout = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refreshed.json()["refresh_token"]},
    )
    assert logout.status_code == 204


async def test_water_flow(user: dict) -> None:
    client: AsyncClient = user["client"]
    headers = user["headers"]
    today = date.today().isoformat()

    created = await client.post(
        "/api/v1/water/entries",
        headers=headers,
        json={"amount_ml": 250, "note": "早餐"},
    )
    assert created.status_code == 201, created.text
    created_data = created.json()
    assert created_data["total_day_ml"] >= 250

    day = await client.get(f"/api/v1/water/day/{today}", headers=headers)
    assert day.status_code == 200
    assert day.json()["total_ml"] >= 250

    week = await client.get("/api/v1/water/week", headers=headers)
    assert week.status_code == 200
    assert len(week.json()["items"]) == 7

    deleted = await client.delete(
        f"/api/v1/water/entries/{created_data['id']}", headers=headers
    )
    assert deleted.status_code == 204


async def test_todo_flow(user: dict) -> None:
    client: AsyncClient = user["client"]
    headers = user["headers"]
    today = date.today().isoformat()

    created = await client.post(
        "/api/v1/todos",
        headers=headers,
        json={"title": "整理钩织进度", "due_date": today, "priority": "high"},
    )
    assert created.status_code == 201, created.text
    todo_id = created.json()["id"]

    pending = await client.get("/api/v1/todos/pending-count", headers=headers)
    assert pending.status_code == 200
    assert pending.json()["pending_count"] >= 1

    updated = await client.patch(
        f"/api/v1/todos/{todo_id}", headers=headers, json={"done": True}
    )
    assert updated.status_code == 200
    assert updated.json()["done"] is True

    filtered = await client.get(
        f"/api/v1/todos?due={today}&done=true", headers=headers
    )
    assert filtered.status_code == 200
    assert any(item["id"] == todo_id for item in filtered.json())

    deleted = await client.delete(f"/api/v1/todos/{todo_id}", headers=headers)
    assert deleted.status_code == 204


async def test_crochet_flow(user: dict) -> None:
    client: AsyncClient = user["client"]
    headers = user["headers"]

    created = await client.post(
        "/api/v1/crochet/projects",
        headers=headers,
        json={
            "name": "奶油云朵围巾",
            "description": "桂花针",
            "tags": ["围巾", "桂花针"],
            "color": "#f1c27d",
        },
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]

    detail = await client.get(f"/api/v1/crochet/projects/{project_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["tags"] == ["围巾", "桂花针"]

    updated = await client.patch(
        f"/api/v1/crochet/projects/{project_id}",
        headers=headers,
        json={"status": "completed"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "completed"

    invalid_upload = await client.post(
        f"/api/v1/crochet/projects/{project_id}/images/upload-url",
        headers=headers,
        json={"content_type": "image/svg+xml"},
    )
    assert invalid_upload.status_code == 422

    upload = await client.post(
        f"/api/v1/crochet/projects/{project_id}/images/upload-url",
        headers=headers,
        json={"content_type": "image/png", "filename": "cover.png"},
    )
    assert upload.status_code == 200, upload.text
    upload_data = upload.json()
    assert upload_data["upload_url"]
    async with httpx.AsyncClient(timeout=10) as raw:
        put = await raw.put(
            upload_data["upload_url"],
            content=b"fake-image-bytes",
            headers={"Content-Type": "image/png"},
        )
    assert put.status_code == 200, put.text

    confirm = await client.post(
        f"/api/v1/crochet/projects/{project_id}/images/confirm",
        headers=headers,
        json={
            "object_key": upload_data["object_key"],
            "width": 120,
            "height": 80,
            "sort_order": 0,
        },
    )
    assert confirm.status_code == 200, confirm.text

    detail_after = await client.get(
        f"/api/v1/crochet/projects/{project_id}", headers=headers
    )
    assert detail_after.status_code == 200
    assert len(detail_after.json()["images"]) == 1
    assert detail_after.json()["cover_url"]

    listed = await client.get(
        "/api/v1/crochet/projects?status=completed", headers=headers
    )
    assert listed.status_code == 200
    listed_project = next(
        item for item in listed.json()["items"] if item["id"] == project_id
    )
    assert listed_project["cover_url"]

    deleted = await client.delete(
        f"/api/v1/crochet/projects/{project_id}", headers=headers
    )
    assert deleted.status_code == 204


async def test_journal_flow(user: dict) -> None:
    client: AsyncClient = user["client"]
    headers = user["headers"]
    today = date.today()
    today_str = today.isoformat()

    calendar = await client.get(
        f"/api/v1/journal/calendar?year={today.year}&month={today.month}",
        headers=headers,
    )
    assert calendar.status_code == 200

    diary = await client.post(
        "/api/v1/journal/diary",
        headers=headers,
        json={
            "record_date": today_str,
            "title": "今天状态不错",
            "mood": "good",
            "content": "完成了围巾一段",
        },
    )
    assert diary.status_code == 201, diary.text
    diary_id = diary.json()["id"]

    body = await client.put(
        f"/api/v1/journal/body/{today_str}",
        headers=headers,
        json={
            "period": True,
            "period_start": True,
            "flow": "medium",
            "pain": "mild",
            "symptoms": ["腹痛"],
        },
    )
    assert body.status_code == 200, body.text
    assert len(body.json()["records"]) == 1

    day = await client.get(f"/api/v1/journal/day/{today_str}", headers=headers)
    assert day.status_code == 200
    kinds = [group["kind"] for group in day.json()["groups"]]
    assert "body" in kinds
    assert "diary" in kinds

    detail = await client.get(f"/api/v1/journal/records/{diary_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["title"] == "今天状态不错"

    deleted = await client.delete(f"/api/v1/journal/records/{diary_id}", headers=headers)
    assert deleted.status_code == 204


async def test_preferences_flow(user: dict) -> None:
    client: AsyncClient = user["client"]
    headers = user["headers"]

    tabs = await client.put(
        "/api/v1/preferences/tabs",
        headers=headers,
        json={"bottom_tab_ids": ["home", "water", "todo", "crochet", "journal"]},
    )
    assert tabs.status_code == 200
    assert len(tabs.json()["bottom_tab_ids"]) == 5

    types = await client.put(
        "/api/v1/preferences/journal-types",
        headers=headers,
        json={
            "journal_type_filters": [
                {"id": "diary", "label": "日记", "icon": "edit_note", "enabled": True},
                {"id": "water", "label": "喝水", "icon": "water_drop", "enabled": False},
            ]
        },
    )
    assert types.status_code == 200
    assert types.json()["journal_type_filters"][1]["enabled"] is False

    goal = await client.put(
        "/api/v1/preferences/water-goal",
        headers=headers,
        json={"water_goal_ml": 2500},
    )
    assert goal.status_code == 200
    assert goal.json()["water_goal_ml"] == 2500

    prefs = await client.get("/api/v1/preferences", headers=headers)
    assert prefs.status_code == 200
    assert prefs.json()["water_goal_ml"] == 2500


async def test_sync_import_flow(user: dict) -> None:
    client: AsyncClient = user["client"]
    headers = user["headers"]
    today = date.today().isoformat()
    now = datetime.now(UTC).isoformat()

    payload = {
        "client_id": "browser-import-1",
        "payload": {
            "water_entries": [
                {"id": "w-1", "amount": 250, "time": now, "note": "导入"},
            ],
            "todos": [
                {"id": "t-1", "title": "导入待办", "due": today, "done": False},
            ],
            "crochet_projects": [
                {
                    "id": "p-1",
                    "name": "导入作品",
                    "description": "",
                    "status": "in_progress",
                    "tags": ["导入"],
                },
            ],
            "journal_records": [
                {
                    "id": "j-1",
                    "kind": "diary",
                    "date": today,
                    "title": "导入日记",
                    "summary": "正文",
                    "time": now,
                    "payload": {"mood": "good", "content": "正文"},
                },
            ],
        },
    }

    first = await client.post("/api/v1/sync/import-local", headers=headers, json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["imported"] == 4

    second = await client.post("/api/v1/sync/import-local", headers=headers, json=payload)
    assert second.status_code == 200
    assert second.json()["imported"] == 0
    assert second.json()["skipped"] == 4

    water_day = await client.get(f"/api/v1/water/day/{today}", headers=headers)
    assert water_day.json()["total_ml"] == 250

    todos = await client.get("/api/v1/todos", headers=headers)
    assert any(item["title"] == "导入待办" for item in todos.json())


async def test_recipe_create_flow(user: dict) -> None:
    client: AsyncClient = user["client"]
    headers = user["headers"]

    created = await client.post(
        "/api/v1/recipes",
        headers=headers,
        json={"name": "番茄炒蛋"},
    )
    assert created.status_code == 201, created.text
    recipe = created.json()
    assert recipe["name"] == "番茄炒蛋"
    assert recipe["source"]["platform"] == "manual"

    listed = await client.get("/api/v1/recipes", headers=headers)
    assert listed.status_code == 200
    assert any(item["id"] == recipe["id"] for item in listed.json())


async def test_requires_auth(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
