# 小红书数据采集服务（独立进程）

按 [docs/小红书数据采集集成方案.md](../docs/小红书数据采集集成方案.md) 实现的独立采集服务：
**任务队列 + 数据源适配器 + PostgreSQL 落库 + 图片转存 MinIO**，与业务服务解耦。

> ⚠️ 合规提示：本服务的数据源适配器默认使用 `mock`（演示）。
> 切换到 `tikhub` / `mediacrawler` 前，请务必阅读
> [docs/小红书数据采集可行性调研.md](../docs/小红书数据采集可行性调研.md) §6，
> 确认数据来源授权与法律风险（平台条款禁止抓取，已有民事/刑事判例）。

## 架构

```
业务服务 ──POST /v1/tasks (X-API-Key)──► 采集服务 (FastAPI :8100)
                                          ├─ TaskWorker（asyncio 队列 + 消费者）
                                          ├─ 数据源适配器（mock / tikhub / mediacrawler）
                                          ├─ PostgreSQL shiguang_collect
                                          └─ 图片 → MinIO（bucket: shiguang, 前缀 xhs/）
```

## 目录结构

```
collector/
├── app/
│   ├── main.py            # FastAPI 入口（lifespan：建表 + 启动 worker）
│   ├── api/               # /v1 路由、X-API-Key 鉴权
│   ├── models/            # collect_task / note / note_image / note_snapshot / author / sync_log
│   ├── schemas/           # Pydantic 契约
│   ├── services/          # worker / collect_service（采集流程）/ task_service / storage
│   ├── sources/           # 数据源适配器抽象与实现
│   └── db/                # async SQLAlchemy 连接
└── tests/                 # 端到端测试（mock 适配器跑通全链路）
```

## 快速开始

```bash
# 1. 中间件复用 backend 的 PostgreSQL / MinIO（已在运行则跳过）
cd ../backend && docker compose -f docker-compose.middleware.yml up -d

# 2. 创建独立数据库（一次）
docker exec shiguang-postgres psql -U shiguang -d postgres -c \
  "CREATE DATABASE shiguang_collect"

# 3. 安装依赖
python3.14 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 4. 配置
cp .env.example .env   # 默认即 mock 数据源，开箱即用

# 5. 启动（lifespan 自动建表 + 启动 worker）
uvicorn app.main:app --host 0.0.0.0 --port 8100
```

## API（内部服务调用，需 `X-API-Key: <COLLECTOR_API_KEY>`）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/v1/tasks` | 创建采集任务 `{ keyword, sort_type?, note_type?, time_filter?, max_pages?, download_images?, callback_url? }` |
| GET | `/v1/tasks/{id}` | 查询任务状态 / 进度 / 错误 |
| POST | `/v1/tasks/{id}/cancel` | 取消进行中任务 |
| GET | `/v1/search?keyword=&page=` | **实时搜索**（仅浏览，不落库；含封面/作者） |
| GET | `/v1/notes/preview/{note_id}` | 实时预览笔记详情（正文 + 全部图片，不落库） |
| POST | `/v1/notes/fetch` | **收藏转存**：拉详情 + 下载选中图片到 MinIO + 落库（`image_indices` 为空 = 全部） |
| GET | `/v1/notes?task_id=&keyword=&limit=&offset=` | 查询已入库笔记（含转存图片 URL） |
| DELETE | `/v1/notes/{note_id}` | 按合规要求删除单条笔记（含图片元数据与快照） |
| POST | `/v1/schedules` | 创建定时增量计划 `{ keyword, interval_minutes, max_pages, ... }` |
| GET | `/v1/schedules` | 定时计划列表 |
| POST | `/v1/schedules/{id}/trigger` | 手动立即触发一次（增量） |
| DELETE | `/v1/schedules/{id}` | 删除定时计划 |
| GET | `/v1/cost-logs?limit=&offset=` | TikHub 调用费用日志（估算 = 次数 × 单价） |
| GET | `/v1/cost-logs/summary` | 费用汇总（总调用/总费用/缓存命中） |
| GET | `/healthz` | 健康检查（无需鉴权） |

**定时增量**：后台调度循环（30s tick）检查 `collect_schedule` 中到期（`last_run_at + interval` 已过）的启用计划，自动创建采集任务并更新 `last_run_at`；重复采集按 `note_id` 去重并追加互动快照。

## 费用控制（重要）

TikHub 按次计费（默认单价 `COLLECTOR_COST_PER_CALL=0.001` USD，可按实际账单调整）。每次操作的真实调用数：

| 操作 | TikHub 调用 | 说明 |
|------|------------|------|
| 搜索 | 1 次 | **命中缓存 0 次**（结果缓存 `COLLECTOR_SEARCH_CACHE_TTL=900s`） |
| 预览 | 1 次 | **命中缓存 0 次**（详情缓存 `COLLECTOR_PREVIEW_CACHE_TTL=3600s`） |
| 收藏（fetch） | 1 次（详情） | 图片下载走小红书 CDN，不计费；业务后端已做「先查重再 fetch」，重复收藏不扣费 |

省钱要点：
- 搜索结果按「关键词+页码」缓存（缓存键含数据源名，切换数据源不会串数据）；
- 预览详情按笔记 ID 缓存，重复预览同一篇不花钱；
- 业务后端 `POST /xhs/favorites` 先查本地是否已收藏，已存在直接返回、不调用采集服务；
- 前端搜索带防抖（400ms），避免连续输入触发多次搜索。

费用核对：`GET /v1/cost-logs` / `GET /v1/cost-logs/summary`（估算值，精确账单以 TikHub 控制台为准）。

调用示例：

```bash
curl -X POST http://localhost:8100/v1/tasks \
  -H "X-API-Key: dev-collector-key" -H "Content-Type: application/json" \
  -d '{"keyword":"家常菜","max_pages":2,"download_images":true}'
```

## 数据源适配器

| 适配器 | 配置 | 说明 |
|--------|------|------|
| `mock`（默认） | `COLLECTOR_SOURCE=mock` | 确定性假数据 + 本地生成占位图，离线跑通全链路 |
| `tikhub` | `COLLECTOR_SOURCE=tikhub` + `TIKHUB_API_KEY` | 商业 API：搜索 + 图文详情 + 图片下载（字段映射基于公开文档，接入前需按真实响应核对；**数据来源授权需自行确认**） |
| `mediacrawler` | `COLLECTOR_SOURCE=mediacrawler` | 占位：需先部署 MediaCrawler 并配置产物/服务对接（非商业学习许可，生产化前解决授权） |

切换适配器只需改配置，采集流程与落库逻辑不变（`XHSDataSource` 抽象）。

## 数据模型（对齐集成方案 §4）

- `collect_task` — 任务与调度配置（keyword / sort / pages / status / progress / error）
- `note` — 笔记主体（`note_id` 唯一去重，重复采集更新信息 + 追加互动快照）
- `note_image` — 图片元数据 + 转存对象存储的 `object_key`（按 `note_id + index` 去重）
- `note_snapshot` — 互动数据历史快照（点赞/收藏/评论）
- `author` — 作者信息（`author_id` 去重）
- `sync_log` — 每页采集日志（含失败明细）

去重规则：`note_id` 唯一业务键；重复采集时更新笔记信息与最新互动快照；图片按 `(note_id, index)` 去重，已转存跳过。

## 测试

```bash
pytest
```

端到端覆盖：任务创建 → worker 执行（mock 12 条 × 3 页）→ 笔记落库 → 图片转存 MinIO →
按任务/关键词过滤 → 合规删除单条 → 任务取消。

## 生产化待办

- [ ] Alembic 迁移（当前 lifespan 自动 `create_all`，仅适合开发）
- [ ] 任务队列换 Redis Stream / Celery（当前为进程内 asyncio 队列，重启不恢复排队）
- [ ] 任务回调 `callback_url`（完成/失败时 POST 通知业务服务）
- [ ] 定时调度（关键词列表增量采集）
- [ ] 缩略图异步生成、图片 hash 去重
- [ ] 指标与告警（任务成功率、失败率、数据延迟）
