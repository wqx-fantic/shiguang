# 生活工坊 · 后端 API

Python 3.14 + FastAPI + PostgreSQL + Redis，面向 Docker 部署。

## 技术栈

| 层级 | 选型 |
|------|------|
| Web 框架 | FastAPI + Uvicorn |
| ORM / 迁移 | SQLAlchemy 2 (async) + Alembic |
| 数据库 | PostgreSQL 17 |
| 缓存 | Redis 7 |
| 对象存储 | MinIO（开发）/ S3 兼容 OSS（生产） |
| 配置 | YAML（`config/`）+ 环境变量覆盖 |
| 容器 | Docker Compose |

## 目录结构

```
backend/
├── app/
│   ├── api/          # 路由与依赖注入
│   ├── core/         # 配置、日志、生命周期
│   ├── db/           # PostgreSQL / Redis 连接
│   ├── models/       # SQLAlchemy 模型
│   ├── schemas/      # Pydantic 请求/响应
│   └── main.py       # 应用入口
├── alembic/          # 数据库迁移
├── config/           # 环境配置文件
├── tests/
├── Dockerfile
├── docker-compose.yml              # 完整栈（API + 中间件）
└── docker-compose.middleware.yml   # 仅中间件（本地开发）
```

## 快速开始

### 1. 启动中间件（Rancher Desktop）

在 Rancher Desktop 中确保 Docker 已启用，然后：

```bash
cd backend
docker compose -f docker-compose.middleware.yml up -d
```

将启动：
- PostgreSQL：`localhost:5432`（用户/密码/库：`shiguang`）
- Redis：`localhost:6379`
- MinIO：`localhost:9000`（控制台 `http://localhost:9001`，账号 `shiguang` / `shiguang123`）
- Bucket：`shiguang`（初始化后公开读，仅供本地开发）

本地 API 使用 `config/development.yaml` 中的 storage 配置，无需额外环境变量。

### 2. 安装依赖并运行 API

```bash
cd backend
python3.14 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. 验证

- 根路径：http://localhost:8000/
- 健康检查：http://localhost:8000/api/v1/health
- 就绪探针（含 PG/Redis）：http://localhost:8000/api/v1/ready
- API 文档：http://localhost:8000/docs

## 配置说明

配置文件按环境分层合并：

1. `config/default.yaml` — 默认配置
2. `config/{APP_ENV}.yaml` — 环境覆盖（`development` / `production` / `docker`）

环境变量可覆盖敏感项（优先级最高）：

| 变量 | 说明 |
|------|------|
| `APP_ENV` | 运行环境 |
| `APP_SECRET_KEY` | 应用密钥 |
| `POSTGRES_HOST` / `POSTGRES_PORT` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | 数据库 |
| `REDIS_HOST` / `REDIS_PORT` / `REDIS_PASSWORD` | Redis |
| `STORAGE_ENDPOINT_URL` / `STORAGE_ACCESS_KEY` / `STORAGE_SECRET_KEY` / `STORAGE_BUCKET` / `STORAGE_PUBLIC_BASE_URL` | 对象存储（钩织图片） |

## 对象存储（MinIO）

钩织图片使用 **S3 兼容预签名直传**，文件存 MinIO/OSS，PostgreSQL 只存 `object_key`。

| 服务 | 地址 |
|------|------|
| S3 API | http://localhost:9000 |
| MinIO Console | http://localhost:9001 |
| 公开读前缀（开发） | http://localhost:9000/shiguang/ |

上传流程：

1. `POST /api/v1/crochet/projects/{id}/images/upload-url` → 获取 presigned PUT URL
2. 前端 `PUT` 直传 MinIO
3. `POST /api/v1/crochet/projects/{id}/images/confirm` → 写入数据库

详见 [docs/后端设计文档.md](../docs/后端设计文档.md) §13。

## Docker 全栈部署

```bash
cd backend
docker compose up -d --build
```

API 默认暴露在 `http://localhost:8000`。

生产环境请修改 `APP_SECRET_KEY` 与数据库密码：

```bash
APP_SECRET_KEY=your-secret POSTGRES_PASSWORD=your-password docker compose up -d --build
```

## 数据库迁移

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## 测试

```bash
pytest
```

## 与前端联调

前端 Vite 开发服务器默认 `http://localhost:5173`，已在 `config/default.yaml` 的 CORS 中放行。

**前端 API 接入顺序与逐步实施说明**（认证 → 待办/喝水 → 钩织 → 记万物 → 偏好 → 今日 → 迁移清理）见设计文档 **§12**：[docs/后端设计文档.md](../docs/后端设计文档.md#12-前端-api-接入方案废弃-localstorage)

本地环境变量示例：

```bash
# frontend/.env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

## 已实现 API（`/api/v1`）

| 模块 | 路由 |
|------|------|
| 认证 | `POST /auth/register`、`POST /auth/login`、`POST /auth/refresh`、`POST /auth/logout` |
| 用户 | `GET /users/me` |
| 今日聚合 | `GET /home/summary` |
| 喝水 | `GET /water/day/{date}`、`GET /water/week`、`POST /water/entries`、`DELETE /water/entries/{id}` |
| 待办 | `GET /todos`、`GET /todos/pending-count`、`POST /todos`、`PATCH /todos/{id}`、`DELETE /todos/{id}` |
| 钩织 | `GET/POST /crochet/projects`、`GET/PATCH/DELETE /crochet/projects/{id}`、图片预签名上传/确认 |
| 记万物 | `GET /journal/calendar`、`GET /journal/day/{date}`、`POST /journal/diary`、`PUT /journal/body/{date}`、记录详情/删除 |
| 偏好 | `GET /preferences`、`PUT /preferences/tabs`、`PUT /preferences/journal-types` |
| 小红书素材 | `GET /xhs/search`（实时搜索）、`GET /xhs/preview/{note_id}`、`POST /xhs/favorites`（收藏转菜谱/钩织） |
| 菜谱 | `GET/PATCH/DELETE /recipes`、`GET /recipes/{id}`（收藏转换存储，含来源溯源） |
| 数据迁移 | `POST /sync/import-local` |

数据库迁移已生成并应用：`alembic upgrade head`。

## 设计文档

完整表结构、API 契约、性能策略与代码规范见：[docs/后端设计文档.md](../docs/后端设计文档.md)
