# 生活工坊 · 生产部署手册

> 面向 Agent / 运维：本文档不含密钥。敏感项见 [`deploy/.env.local`](./.env.local)（本机）与 [`deploy/.env`](./.env)（生产密钥，勿提交 Git）。

## 1. 服务器

| 项 | 值 |
|----|-----|
| 云厂商 / 地域 | 腾讯云 · 上海 |
| 公网 IP | `YOUR_SERVER_IP` |
| 操作系统 | CentOS 7.6 |
| 规格 | 4 核 CPU / 4 GB 内存 / 40 GB SSD |
| SSH 端口 | `22` |
| SSH 用户 | `root`（凭证见 `deploy/.env.local`） |
| 部署根目录 | `/opt/shiguang` |
| 防火墙 | 已放行 **80**（HTTP）；443 待域名/SSL 就绪后开放 |

### 1.1 本机 Agent 环境变量

Agent 操作服务器前，在本机加载：

```bash
source deploy/.env.local
```

变量说明见 [`deploy/.env.local.example`](./.env.local.example)。生产业务密钥在 `deploy/.env`，部署时需同步到服务器 `/opt/shiguang/deploy/.env`。

---

## 2. 服务架构

```
                    ┌─────────────────────────────────────┐
  浏览器 ──HTTP:80─►│  shiguang-nginx                     │
                    │  /           → frontend:80          │
                    │  /api/       → api:8000             │
                    │  /storage/   → minio:9000 (S3 公开读) │
                    └─────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
  shiguang-frontend    shiguang-api          shiguang-collector
  (Nginx 静态)         (FastAPI :8000)       (FastAPI :8100)
        │                     │                     │
        │              ┌──────┴──────┐              │
        │              ▼             ▼              ▼
        │         postgres      redis          postgres
        │         (shiguang)                 (shiguang_collect)
        │              │
        └──────────────┴──────────────────────────► minio
```

### 2.1 容器清单

| 容器名 | 镜像/构建 | 对外端口 | 说明 |
|--------|-----------|----------|------|
| `shiguang-nginx` | `nginx:1.27-alpine` | **80** | 唯一对外入口 |
| `shiguang-frontend` | 本地构建 `shiguang-frontend` | 内网 | Vue 静态资源 |
| `shiguang-api` | 本地构建 `shiguang-api` | 内网 | 后端 API，启动前跑 Alembic |
| `shiguang-collector` | 本地构建 `shiguang-collector` | 内网 | 小红书采集（TikHub） |
| `shiguang-postgres` | `postgres:17-alpine` | 内网 | 主库 + `shiguang_collect` |
| `shiguang-redis` | `redis:7-alpine` | 内网 | 缓存 / 限流 |
| `shiguang-minio` | `minio/minio:latest` | 内网 | 对象存储 |
| `shiguang-minio-init` | `minio/mc:latest` | — | 一次性建桶 |

Compose 文件：[`deploy/docker-compose.prod.yml`](./docker-compose.prod.yml)

---

## 3. 对外访问地址

| 用途 | URL |
|------|-----|
| 前端 | http://YOUR_SERVER_IP/ |
| API 前缀 | http://YOUR_SERVER_IP/api/v1 |
| 健康检查 | http://YOUR_SERVER_IP/api/v1/health |
| 就绪探针 | http://YOUR_SERVER_IP/api/v1/ready |
| 对象存储公开读 | http://YOUR_SERVER_IP/storage/shiguang/ |

域名与 SSL 就绪后：更新 `deploy/.env` 中 `PUBLIC_BASE_URL`、`STORAGE_*`、`APP_CORS_ORIGINS`，并按 [`deploy/nginx/ssl/README.md`](./nginx/ssl/README.md) 启用 HTTPS。

---

## 4. 宿主机目录（可迁移）

```
/opt/shiguang/
├── backend/ frontend/ collector/ deploy/   # 代码（tar 包解压）
├── deploy/.env                             # 生产环境变量（密钥）
├── data/
│   ├── postgres/    # PG 数据（uid=70）
│   ├── redis/
│   └── minio/
└── logs/
    ├── nginx/       # 按天轮转（/etc/logrotate.d/shiguang）
    ├── api/
    └── collector/
```

> ⚠️ **不要直接复制 `data/postgres` 到新机器。** PG 数据目录的二进制格式绑定大版本与
> libc collation 规则，本项目已从 `postgres:17-alpine`（musl）换到 `pgvector/pgvector:pg17`（glibc），
> 直接搬数据目录会起不来或索引静默错乱。迁移一律走逻辑备份，见 §4.1。

`data/redis`（缓存，可丢）与 `data/minio`（对象，由 `mc mirror` 处理）不受此限制。

### 4.1 迁移到新服务器

```bash
# ── 旧机器 ──
cd /opt/shiguang
./deploy/scripts/backup.sh              # 产出 backups/shiguang-backup-<时间戳>/
tar czf migrate.tar.gz backups/shiguang-backup-<时间戳>
# 连同代码包一起 scp 到新机器

# ── 新机器 ──
cd /opt/shiguang                        # 解压代码
cp backups/shiguang-backup-*/env.snapshot deploy/.env   # 或手工重建 .env
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env up -d --build
docker exec shiguang-api alembic upgrade head           # 先建好 schema
./deploy/scripts/restore.sh backups/shiguang-backup-<时间戳>
docker restart shiguang-api             # 让连接池重连
```

备份包内的 `MANIFEST.txt` 记录了源站 PG 版本、alembic head 与已装扩展，还原前先核对一遍。

⚠️ **备份没演练过就等于没有备份。** 换机器之前先在本机或临时机器完整跑一次 `restore.sh`。

---

## 5. 环境变量索引

### 5.1 生产（`deploy/.env` → 服务器）

| 变量 | 用途 |
|------|------|
| `DATA_DIR` / `LOG_DIR` | 宿主机挂载路径 |
| `HTTP_PORT` | Nginx 对外端口（默认 80） |
| `PUBLIC_BASE_URL` | 公网基地址 |
| `APP_SECRET_KEY` | JWT 等应用密钥 |
| `POSTGRES_*` | 数据库连接 |
| `STORAGE_*` | MinIO；`STORAGE_ENDPOINT_URL` 为浏览器可达地址（经 Nginx `/storage/`） |
| `APP_CORS_ORIGINS` | 逗号分隔，含前端来源 |
| `COLLECTOR_API_KEY` | API ↔ Collector 内部鉴权 |
| `COLLECTOR_SOURCE` | `tikhub` |
| `TIKHUB_API_KEY` | TikHub 外部 API |
| `AI_API_KEY` | 智谱开放平台 Key；留空则 `/api/v1/ai/*` 返回 `AI_DISABLED`，其余功能不受影响 |
| `AI_CHAT_MODEL` | 文本与工具调用模型，默认 `glm-4-flash`（勿用 `glm-4.7-flash` 流式易 429）|
| `AI_CHAT_MODEL_FALLBACK` | 主模型限流时回退，默认 `glm-4.5-flash` |
| `AI_VISION_MODEL` | 仅消息带图片时使用，默认 `glm-4.6v-flash` |
| `VITE_DEFAULT_*` | 前端构建时内置账号提示 |

模板：[`deploy/.env.production.example`](./.env.production.example)

### 5.2 本机 Agent（`deploy/.env.local`）

| 变量 | 用途 |
|------|------|
| `DEPLOY_SSH_HOST` / `DEPLOY_SSH_USER` / `DEPLOY_SSH_PORT` | SSH 连接 |
| `DEPLOY_SSH_PASSWORD` 或 `DEPLOY_SSH_KEY_PATH` | 认证（二选一） |
| `DEPLOY_APP_ROOT` | 服务器部署根目录 |
| `DEPLOY_ENV_FILE` | 本机生产 `.env` 路径 |

---

## 6. Agent 更新代码流程

> CentOS 7 服务器拉 Docker Hub / apt 极慢，**推荐在本机（macOS）交叉构建 amd64 镜像后上传**。

### 6.1 一键脚本（推荐）

```bash
source deploy/.env.local
./deploy/scripts/deploy-from-local.sh
```

### 6.2 手动步骤

```bash
source deploy/.env.local

# 1. 前端：本机构建 dist（Dockerfile 使用预构建产物，不在服务器跑 pnpm）
cd frontend && VITE_API_BASE_URL=/api/v1 npx pnpm build && cd ..

# 2. 打包代码（含 frontend/dist，不含 node_modules/.venv）
./deploy/scripts/package.sh /tmp/shiguang-deploy.tar.gz

# 3. 本机构建 linux/amd64 镜像
docker build --platform linux/amd64 -t shiguang-api:latest ./backend
docker build --platform linux/amd64 -t shiguang-collector:latest ./collector
docker build --platform linux/amd64 -t shiguang-frontend:latest ./frontend

# 4. 上传并加载
sshpass -e scp /tmp/shiguang-deploy.tar.gz ${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}:/tmp/
sshpass -e scp ${DEPLOY_ENV_FILE} ${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}:/tmp/shiguang.env
docker save shiguang-api shiguang-collector shiguang-frontend | gzip > /tmp/shiguang-images.tar.gz
sshpass -e scp /tmp/shiguang-images.tar.gz ${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST}:/tmp/

# 5. 服务器解压 & 重启
ssh ${DEPLOY_SSH_USER}@${DEPLOY_SSH_HOST} <<'REMOTE'
  cd /opt/shiguang && tar -xzf /tmp/shiguang-deploy.tar.gz
  mv /tmp/shiguang.env /opt/shiguang/deploy/.env
  gunzip -c /tmp/shiguang-images.tar.gz | docker load
  cd /opt/shiguang/deploy
  docker compose -f docker-compose.prod.yml --env-file .env up -d --no-build
REMOTE

# 6. 验证
curl -sf http://${DEPLOY_SSH_HOST}/api/v1/health
curl -sf http://${DEPLOY_SSH_HOST}/api/v1/ready
```

仅更新 API 时，可只构建/上传 `shiguang-api` 镜像并 `docker compose up -d --no-build api`。

---

## 7. 关键注意事项（踩坑记录）

### 7.1 CentOS 7 + Postgres 17

Postgres 容器在默认 seccomp 下 `initdb` 会报 `Operation not permitted`（`pg_wal` 写入失败）。已在 compose 中为 postgres 设置：

```yaml
security_opt:
  - seccomp=unconfined
```

**勿删除**，否则 PG 无法启动。

### 7.2 Docker 安装与镜像加速

- 官方 `get.docker.com` 在 CentOS 7 上可能失败，使用阿里云源：
  `https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo`
- `/etc/docker/daemon.json` 需配置国内 mirror（如 `https://mirror.ccs.tencentyun.com`）

### 7.3 构建策略

| 组件 | 建议 |
|------|------|
| frontend | **本机** `pnpm build` → Dockerfile 只 COPY `dist/` |
| api / collector | **本机** `docker build --platform linux/amd64` 后 `docker save` 上传 |
| 中间件 | 服务器 `docker pull`（走 mirror） |

服务器仅 4 GB 内存且无 swap 时易 OOM；已加 2 GB swap（`/swapfile`）。

### 7.4 依赖与配置

- `backend/pyproject.toml` 必须包含 **`httpx`**（`xhs_service` 依赖，非 dev 可选）
- 生产 CORS 通过环境变量 **`APP_CORS_ORIGINS`** 注入（见 `backend/app/core/config.py`）
- 前端生产 **`VITE_API_BASE_URL=/api/v1`**（相对路径，走 Nginx 同源）
- Collector 使用独立库 **`shiguang_collect`**（`deploy/postgres/init/01-create-collect-db.sql`）
- MinIO 浏览器直传：`STORAGE_ENDPOINT_URL=http://<IP>/storage`（与 Nginx rewrite 一致）

### 7.5 AI 知识库（2026-08 新增）

- **换镜像会清库**：`postgres:17-alpine` → `pgvector/pgvector:pg17` 属于跨 libc 迁移，
  必须 `rm -rf ${DATA_DIR}/postgres` 后重建 schema。升级步骤见 `docs/AI知识库实施清单.md`
- **模型别改回 `glm-4.6v-flash`**：免费额度限流严重（`1305` / 429），多轮工具调用跑不完。
  文本走 `glm-4.5-flash`，视觉模型只在带图时启用
- **SSE 不能被 Nginx 缓冲**：`/api/v1/ai/chat` 有独立 location（`proxy_buffering off` +
  `proxy_read_timeout 300s`）。放进通用 `/api/` 会导致前端等整段生成完才看到第一个字
- **Redis 要设 `maxmemory`**：只加 `mem_limit` 的话 Redis 撑满后是被 OOM Killer 杀掉，
  而不是按 LRU 淘汰键
- 检索索引由 API 内的后台任务每 60 秒补齐，只在 `AI_API_KEY` 非空时启动

### 7.6 安全

- `deploy/.env`、`deploy/.env.local` **禁止提交 Git**
- 中间件端口不对外暴露，仅 Nginx:80 公开
- root 密码仅保存在 `deploy/.env.local`；建议改 SSH 密钥登录

---

## 8. 常用运维命令

在服务器 `/opt/shiguang/deploy` 下：

```bash
# 状态
docker compose -f docker-compose.prod.yml ps

# 日志
docker logs -f shiguang-api
docker logs -f shiguang-collector

# 重启单服务
docker compose -f docker-compose.prod.yml --env-file .env restart api

# 停止全栈
docker compose -f docker-compose.prod.yml --env-file .env down
```

---

## 9. 相关文件索引

| 文件 | 说明 |
|------|------|
| [`deploy/docker-compose.prod.yml`](./docker-compose.prod.yml) | 生产编排 |
| [`deploy/nginx/conf.d/default.conf`](./nginx/conf.d/default.conf) | 反代规则 |
| [`deploy/scripts/package.sh`](./scripts/package.sh) | 代码打包 |
| [`deploy/scripts/deploy-from-local.sh`](./scripts/deploy-from-local.sh) | 本机一键部署 |
| [`deploy/scripts/remote-install.sh`](./scripts/remote-install.sh) | 服务器首次安装 |
| [`backend/Dockerfile`](../backend/Dockerfile) | API 镜像（含 Alembic entrypoint） |
| [`frontend/Dockerfile`](../frontend/Dockerfile) | 前端镜像（预构建 dist） |
| [`collector/Dockerfile`](../collector/Dockerfile) | Collector 镜像 |

---

## 10. 默认应用账号

内置演示账号（与 `backend/config/default.yaml` 一致，可在 `deploy/.env` 调整 `VITE_DEFAULT_*`）：

- 手机号：`13800000000`
- 密码：见 `deploy/.env` 中 `VITE_DEFAULT_PASSWORD`
