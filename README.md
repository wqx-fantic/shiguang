# 拾光 / 生活工坊

面向手机和桌面浏览器的小型生活工具（可添加到主屏幕使用）。包含今日概览、钩织记录、喝水、待办、记万物、菜谱，以及与后端同步的云端数据。

## 仓库结构

- `frontend/`：Vue 3 + TypeScript + Vite + PWA
- `backend/`：FastAPI + PostgreSQL + Redis
- `collector/`：独立采集服务（默认 mock 数据源）
- `deploy/`：生产部署配置与脚本
- `docs/`：设计与方案文档

## 快速开始

请分别查看：

- [frontend/README.md](frontend/README.md)
- [backend/README.md](backend/README.md)
- [collector/README.md](collector/README.md)
- [deploy/DEPLOY.md](deploy/DEPLOY.md)

本地开发示例账号请通过环境变量 `VITE_DEFAULT_PHONE` / `VITE_DEFAULT_PASSWORD` 或 `backend/config` 自行配置，不要把真实密码提交到仓库。

生产密钥放在未跟踪的 `.env` / `.env.local` 中，不要提交。
