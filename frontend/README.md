# 拾光 · 前端

一个面向手机浏览器与桌面浏览器的小型生活工具 H5，目标形态是“添加到主屏幕后像 App 一样使用”。当前版本包含：

- 今日概览
- 钩织记录（作品、行数进度、线色）
- 喝水记录（每日目标、快速记录、近 7 天）
- 待办事项（今天/全部/已完成）
- 记万物（日记、身体、喝水、待办聚合）
- 手机号登录 / 自动恢复会话

技术栈：Vue 3 + TypeScript + Vite + Vue Router + PWA。

视觉规范来自 Codex skills：`apple-liquid-glass`（Apple 风视觉）与 `apple-design`（流体交互与动效）。

## 接入状态

按 [后端设计文档 §12](../docs/后端设计文档.md) 路线图，**Step 0–7 已全部完成**，业务数据仅存服务端：

- 认证链路（登录、Token 注入、401 自动刷新、登出、自动恢复会话）已接入后端。
- 待办、喝水已接入 REST API，支持乐观更新；记万物日历/日视图聚合中的 todo/water 来自服务端 BFF。
- 钩织已接入 REST API（CRUD + 图片预签名直传 + 客户端 WebP 压缩）。
- 记万物已全量走 BFF：日历标点、日视图分组、日记写入、身体类（经期/爱爱）原子同步、筛选开关。
- 用户偏好已接入：底部 Tab 配置、记万物类型筛选、饮水目标均持久化到服务端。
- 今日首页使用单请求聚合 `GET /home/summary`。
- 首次登录自动检测 localStorage 旧数据并导入云端（`POST /sync/import-local`，幂等），成功后清理全部 `shiguang.*` 业务键。
- 已删除 `useStored` / `demo.ts` / localStorage 业务回退；应用为「已登录即云端模式」。
- 菜谱：左上角菜单「菜单入口」进入；列表为「我收藏的菜谱」（后端真实数据）。
- 小红书素材搜索：菜谱页与钩织页均有「搜小红书」入口，全屏搜索层支持实时搜索 → 预览（可勾选图片）→ 一键收藏 / 多选批量收藏，收藏的图文转换存储为菜谱或钩织记录（后端 `POST /xhs/favorites`），新收藏自动跳转详情。
- 菜谱编辑：详情页可补充分类、时长、难度、份量、食材、步骤（`PATCH /recipes/{id}` payload）。

## 开发

```bash
pnpm install
pnpm dev
```

## 构建

```bash
pnpm build
pnpm preview
```

## 本地联调

后端默认地址 `http://localhost:8000/api/v1`，已内置在 `src/config/api.ts`，无需创建 `.env`。

```bash
# 后端
cd ../backend && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 前端
pnpm dev
```

登录页内置账号：`13800000000` / `change-me`（来自 `config/default.yaml`，可用 `VITE_DEFAULT_PHONE` / `VITE_DEFAULT_PASSWORD` 覆盖）。
