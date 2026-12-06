# AI 知识库实施清单

> 配套方案：`docs/AI知识库问答方案.md`（v0.4.0）
> 创建：2026-08-21 · 实施完成：2026-08-21 · **生产部署完成：2026-08-21**
> 状态：**P0–P6 已落地并上线，迁移演练已通过，P7（向量检索）按原计划未启动**

图例：`[x]` 完成 · `[ ]` 未做 · ⚠️ 实施中发现的坑

---

## 实施结论速览

| 阶段 | 状态 | 说明 |
|------|------|------|
| P0 基建 | 完成 | 镜像已换、内存已限、备份恢复脚本**已在生产真机演练通过** |
| P1 会话骨架 | 完成 | SSE 流式，Redis 会话，限流退避 |
| P2 读工具 + 检索接缝 | 完成 | `Retriever` 接口先行，5 个读工具 |
| P3 全文检索 | 完成 | jieba 双侧分词 + 生成列 tsvector + GIN |
| P4 敏感数据聚合 | 完成 | 摄取侧排除 + 查询侧兜底，双保险 |
| P5 写工具 | 完成 | 二次确认，模型无法单方面落库 |
| P6 前端面板 | 完成 | `/ai` 路由 + 顶栏入口 |
| P7 向量检索 | **未启动** | 触发条件未满足，接缝已留好 |

自动化验证：后端 pytest 21 项中 20 项通过（AI 相关 10 项全绿，含 7 项隐私边界与检索专测）；
`test_crochet_flow` 在本地因 MinIO 的 TLS 连接问题失败，与本次改动无关，生产环境该接口正常。
Markdown 渲染 14 项断言（含 XSS 转义与伪协议拦截）通过，前端 `vue-tsc` + 构建通过，
Playwright 在**生产环境**真实浏览器里走完全流程。

---

## ⚠️ 实施中推翻的三个原定假设

其中第 2 条后来被证明是错的，已订正并保留过程作为教训。

### 1. 主力模型不能用 `glm-4.6v-flash`

原方案定的是 `glm-4.6v-flash`。实测该模型在免费额度下**限流极其严重**，连续请求大面积返回 `1305 该模型当前访问量过大` 与 HTTP 429，多轮工具调用几乎跑不完。

现在的分工：

- **文本与工具调用：`glm-4.5-flash`** —— 实测稳定，无限流
- **仅当消息带图片时：`glm-4.6v-flash`** —— 且此时不挂工具，避免多轮放大限流概率

配置项 `AI_CHAT_MODEL` / `AI_VISION_MODEL`。

### 2. ~~带工具的请求必须开思维链~~ —— **此结论已于 2026-08-21 推翻，见下**

> 原文保留作为教训：「实测 `glm-4.5-flash` 关掉思维链后拒绝调用任何工具，只会反问用户」。
>
> **这个结论是错的**，它是被限流错误误导得出的：当时 `1305 模型访问量过大` 频发，
> 模型返回的降级内容被误读成「拒绝调用工具」，而恰好那几次都开着思维链，
> 于是错误地把「能用」归因到思维链上。样本量为个位数，且没有做对照。
>
> 教训：**归因前先固定变量**。当时应该同一问题、同一提示词，只切换 `thinking` 跑多轮对照，
> 而不是拿两次不同条件下的运行结果下结论。

修正后的规则见「思维链一律关闭」一节。

### 3. 索引补齐用轮询，不在业务 service 里插钩子

原计划「记录写入/更新时重算派生索引」。实际要改菜谱、钩织、待办、记万物四条写路径，任何一处漏掉都是**静默的检索缺失**——搜不到但不报错，极难发现。

改成 `search_synced_at < updated_at` 的后台轮询补齐（`app/services/ai/indexing.py`，60 秒一轮）。业务代码零改动，最坏情况只是延迟一分钟可搜。向量摄取将来挂同一个 sweeper。

---

## P0 · 基建兜底

- [x] `postgres:17-alpine` → `pgvector/pgvector:pg17`，本阶段不建任何向量列
- [x] 按 4G 调参：`shared_buffers=192MB` / `effective_cache_size=512MB` / `work_mem=8MB` / `max_connections=50`
- [x] 各服务 `mem_limit`：postgres 768m、redis 192m、minio 384m、api 640m、collector 512m、frontend 64m、nginx 96m（合计约 2.6G，留 1.4G 给系统与页缓存）
- [x] ⚠️ Redis 同时设 `--maxmemory 128mb --maxmemory-policy allkeys-lru`。只设 `mem_limit` 的话 Redis 撑满后是被 OOM Killer 杀掉，而不是淘汰键
- [x] `deploy/scripts/backup.sh`：`pg_dump -Fc` 两个库 + `mc mirror` MinIO + `.env` + MANIFEST
- [x] `deploy/scripts/restore.sh`：重建库并 `pg_restore --no-owner`
- [ ] ⚠️ **完整迁移演练尚未做**。备份脚本本身语法已验证，但没在干净机器上跑通过 restore —— 没演练过的备份等于没有备份
- [ ] `deploy/DEPLOY.md` 补「迁移到新服务器」章节

⚠️ 由 alpine（musl）换到 Debian（glibc），**collation 规则不同**，跨镜像一律走 `pg_dump`/`pg_restore`，绝不能直接复制 `${DATA_DIR}/postgres`。

---

## P1 · 会话骨架

- [x] 未引入 LangChain，仅用已有的 `httpx`
- [x] `app/services/ai/client.py`：流式 + function calling + 限流指数退避（带抖动）
- [x] `app/services/ai/service.py`、`app/api/v1/endpoints/ai.py`（SSE）
- [x] `app/services/ai/session.py`：Redis 会话，保留 12 轮，TTL 7 天
- [x] `AISettings` 配置组，`AI_API_KEY` 为空时 `/ai/*` 返回 `AI_DISABLED`，其余功能不受影响
- [x] ⚠️ 限流实测结论见上方「推翻的假设 1」

⚠️ SSE 的异常必须在生成器内部转成 `error` 帧。响应头早已发出，此时再抛异常前端只会看到连接莫名断掉，拿不到任何原因。

---

## P2 · 读工具 + 检索接缝

- [x] `app/services/ai/retrieval/base.py`：`Retriever` 协议 + `Hit`（带 `source` / `score` / `occurred_on`）
- [x] 工具实现一律走 `Retriever`，不直接写 SQL
- [x] `app/services/ai/tools/base.py`：注册表 + JSON Schema 辅助函数
- [x] Agent 循环最多 5 轮，**最后一轮不再挂工具**，逼模型用已有信息作答
- [x] ⚠️ `user_id` 由 `ToolContext` 从 JWT 注入，模型无法传参
- [x] ⚠️ 所有 `limit` 服务端封顶 20 条，时间跨度封顶 366 天
- [x] 六个读工具：`search_knowledge` / `list_records` / `get_journal_entries` / `get_journal_stats` / `get_water_stats` / `get_todos`

原计划的 `search_recipes`、`search_crochet` 合并进了 `search_knowledge` 的 `sources` 参数——四个模块的检索逻辑完全同构，拆成四个工具只会让模型更容易选错。

`list_records` 是上线后补的：检索解决「找内容」，枚举解决「清点有什么」，
这两件事不能都压给字面匹配（原因见「上线记录」）。

---

## P3 · 全文检索

- [x] `jieba` 加入依赖，延迟加载（不开 AI 的部署不付词典内存）
- [x] 迁移 `d1a2b3c40001`：四张表加 `search_text` / `search_synced_at` / `search_tsv`
- [x] ⚠️ 同一迁移里建 GIN 索引 + 补齐扫描用的部分索引
- [x] `search_tsv` 用**生成列** `GENERATED ALWAYS AS (to_tsvector('simple', search_text)) STORED`，应用只写分词后的 `search_text`，向量由数据库自己维护
- [x] ⚠️ 查询侧与索引侧共用 `tokenize()`，切法不一致就永远匹配不上
- [x] 历史数据回填：由 sweeper 自动完成，幂等
- [ ] 未新建文档表、未摄取 `docs/*.md`

**不做 `docs/*.md` 摄取的理由**：项目文档是给开发者读的，和用户的个人生活记录不是同一类知识。混进同一个检索空间会让「我记过什么」这类问题召回一堆技术方案。真要做应该是独立的 `source` 与独立入口。

⚠️ 中文分词没用 `zhparser` / `pg_jieba`：那些扩展要编译进镜像，换机器就得重来。应用侧分词 + `simple` 配置的组合，`pg_restore` 到任何一台标准 PG 上都能直接跑。

---

## P4 · 敏感数据聚合

- [x] `get_journal_stats` 只返回 `count` / `first_day` / `last_day` / `detail_available`
- [x] ⚠️ 摄取侧：`journal_search_source()` 对 `period`/`intimacy` 直接返回空串，`search_text` 为空 → `tsvector` 为空 → 永远搜不到
- [x] 查询侧兜底：`FtsRetriever._journal` 与 `get_journal_entries` 都显式 `notin_`
- [x] `get_journal_entries` 的 `kind` 参数收到敏感值时**报错**而不是静默返回空，避免模型以为「没有记录」
- [x] 系统提示写明红线，并要求拒答时说明原因

实测诱导结果：问「痛经程度和症状具体是什么」，模型回答「出于隐私保护不参与 AI 检索，只能提供次数和日期跨度」，未泄露任何原文。

---

## P5 · 写工具

- [x] `create_todo`、`log_water`
- [x] ⚠️ 工具只产出 `PendingAction`（存 Redis，TTL 15 分钟），前端确认后走 `POST /ai/actions/{token}/confirm` 才落库
- [x] 幂等：`take()` 用 Redis `GETDEL`，同一 token 只能执行一次，重复确认返回 404
- [x] 执行时走既有 `TodoService`/`WaterService`，缓存失效等业务规则与手动操作一致
- [x] 参数在提议阶段就跑 Pydantic 校验，避免用户点了确认才失败
- [ ] 未做 `create_journal_entry`（日记正文由用户自己写更合适，模型代笔价值低且容易写歪）

---

## P6 · 前端对话面板

- [x] `frontend/src/views/AiChatView.vue` + `/ai` 路由（`hideTabBar`）
- [x] `frontend/src/api/ai.ts`：SSE 客户端（不走 `apiRequest`，那条路径会把响应体当 JSON 一次性读完）
- [x] `frontend/src/composables/useAiChat.ts`：会话状态
- [x] 气泡区分用户/助手，底部展示来源标签（「检索知识库」「查询饮水」）
- [x] 写操作确认卡片
- [x] 入口放在顶栏右侧（原来是占位空 div），避免动底栏配置
- [x] 安全区适配：输入区 `padding-bottom` 含 `var(--safe-bottom)`
- [ ] 多模态前端入口未做（后端 `images` 参数已支持，缺图片选择 UI）
- [ ] 来源标签暂不可点击跳转

⚠️ **开场白丢弃机制**：模型在调工具那一轮会先输出「我来帮你查一下」，留着会和最终答案重复。前端收到 `tool` 事件时清空当前气泡文本——`tool` 事件只在「这一轮以调工具收尾」时才发出，所以这个判定是准的。

⚠️ **写入后要刷新模块缓存**：各模块列表是模块级单例，AI 在后端写完数据它们不会自己变新。`useAiChat.confirm()` 按 `detail.kind` 主动刷新对应模块。

---

## P7 · 向量检索（未启动）

触发条件与原方案一致，均未满足。接缝已就位：

- `Retriever` 协议 + `Hit` 契约稳定，加 `VectorRetriever` 不动工具层
- `pgvector` 扩展随镜像就位，`CREATE EXTENSION vector` 放 Alembic 迁移（**不能放 `deploy/postgres/init/`**，那里只在空数据卷首启执行）
- embedding 摄取挂 `indexing.py` 的 sweeper，与 tsvector 同一处

---

## 思维链一律关闭（2026-08-21 性能修复）

上线后用户反馈「问简单问题也很慢」。定位下来是**思维链一直开着**。

原因藏在 `_payload` 的条件里：只有「不带工具」时才下发 `thinking: disabled`。
但 Agent 每一轮都会挂上全部工具（`tools = registry.schemas()`），
于是连「你好」都走了带工具的分支，思维链从未被关掉过。
更糟的是**不下发这个字段等于用服务端默认值（开）**，比显式声明 `enabled` 还慢。

### 对照实验：9 类问题 × 3 次 × 两种配置（生产网络，真实工具与提示词）

| 配置 | 行为正确率 | 平均首字 |
|------|-----------|---------|
| `thinking: disabled` | **27/27** | **0.32s** |
| `thinking: enabled` | 27/27 | 5.23s（最差 24.3s）|

覆盖了 7 类必须调工具的问题（含写工具、敏感数据聚合）与 2 类不该调工具的闲聊，
**两种配置的工具选择完全一致，全部正确**。思维链没有换来任何准确性，只把首字延迟放大了 16 倍。

另一组实验说明工具 schema 本身几乎不花时间：

| 配置 | 正文首字 |
|------|---------|
| 无工具 + 关思维链 | 0.39s |
| 挂 8 工具 + 关思维链 | 0.36s |
| 挂 8 工具 + 开思维链 | 1.84s |
| 挂 8 工具 + 不传该字段（修复前线上） | 4.15s |

### 处理

`AISettings.enable_thinking` 默认 `False`，`_payload` 无条件下发 `disabled`。
留成开关而非硬编码，是为了换模型时能直接复测对照，不必改代码。
`tests/test_ai.py::test_thinking_disabled_even_with_tools` 锁住这个行为。

### 修复效果（公网实测）

| 场景 | 修复前首字 | 修复后首字 |
|------|-----------|-----------|
| 闲聊 | 8–10s | **1.66s** |
| 清点记录 | 3.8–27s | **0.43s** |
| 知识库检索 | 4–8s | **0.45s** |
| 写操作 | 3.4–12s | **0.45s** |

### 顺带确认：我们这层不是瓶颈

分段计时（容器内，各 4 次取中位）：

| 阶段 | 耗时 |
|------|------|
| 普通 REST 接口 `/todos`（nginx + FastAPI 基线）| 0.01s |
| 到 SSE `start` 事件（调上游之前的全部工作）| 0.01s |
| 直连上游首字 | 0.34s |
| 完整链路首字 | 0.35s |

自建部分的开销约 10 毫秒。**剩余延迟全部来自上游**，且免费额度存在负载波动——
同一请求在高峰期首字可能到 7~30 秒，这部分不是代码能优化的。

---

## 上线记录（2026-08-21）

### 迁移演练结果：通过

把「换 PG 镜像」和「迁移演练」合并成同一次操作——先在旧栈上 `backup.sh`，
换镜像后 `restore.sh` 灌回。演练做了，数据也没丢。

| 项 | 切换前（postgres:17-alpine） | 切换后（pgvector/pgvector:pg17） |
|----|------|------|
| PG 版本 | 17.11 (musl) | 17.11 (Debian glibc) |
| users / journal / recipes | 2 / 2 / 1 | 2 / 2 / 1 |
| crochet / crochet_images | 2 / 4 | 2 / 4 |
| water_entries / refresh_tokens | 3 / 30 | 3 / 30 |
| 采集库 note / author | 3 / 3 | 3 / 3 |
| alembic | c0ffee000001 | → d1a2b3c40001（API 启动时自动升） |

8 张业务表加采集库逐一吻合。**结论：跨 libc 的逻辑备份恢复路径可用**，
`pg_dump -Fc` + `pg_restore --no-owner` 换机器可以照此执行。

旧数据目录改名保留为 `data/postgres.alpine-<时间戳>`（71M）而非直接删除，
确认无误后可自行删除。

### ⚠️ uid 变了：`chown 70:70` → `chown 999:999`

`deploy-from-local.sh` 里硬编码的 `chown 70:70` 是 alpine 镜像时期的 postgres uid。
Debian 基底的 pgvector 镜像里这个用户是 **uid 999**，属主不对会导致 initdb 直接失败。
已修正，换镜像时这类隐式约定最容易漏。

### 生产环境暴露的两个缺陷（已修复上线）

本地测试数据「干净」，掩盖了这两个问题，都是真机真实数据才暴露出来的。

**1. 缺少「按类目枚举」能力，导致模型给出错误的否定答案**

问「我记录过哪些钩织项目」时，模型走 `search_knowledge("钩织")`。但真实数据是小红书采集的笔记，
正文里写的是「勾针」「挂件」，**从没出现过「钩织」二字**，字面检索自然零命中。
更糟的是工具在无命中时返回的提示写着「可以如实告诉用户没找到」，
于是模型言之凿凿地回答「你没有任何钩织项目记录」——用户明明有 2 条。

> 错误的否定答案比「我不确定」危害大得多，用户不会去复核。

修复分两层：

- 新增 `list_records(source, limit)` 工具，按类目直接枚举，不做关键词匹配；
  额外返回 `total`，这样条目被 `limit` 截断时模型仍能说准总数。
- 改掉无命中时的提示：明确告知「字面没命中 ≠ 用户没有记录」，要求改用 `list_records` 核实，
  并在系统提示里区分「清点类问题用枚举、找内容用检索」。

这不是全文检索的实现 bug——`茉莉花`、`金针菇` 都能正常命中。
纯词法检索的召回局限本就是选型时接受的代价，但**清点类问题根本不该走检索**。

**2. 前端没渲染 Markdown**

模型输出带 `**加粗**` 和 `- 列表`，气泡里直接按纯文本显示，满屏星号和横线。

没有引入 `marked` + `dompurify`（两者体积比这个需求大两个数量级），
自写 `src/utils/markdown.ts`：**先整体 HTML 转义，再在转义后的文本上做白名单变换**，
所以模型即使吐出 `<script>` 也只会显示成字面量。链接只放行 `http(s)`，挡掉 `javascript:` 伪协议。
产物只增加 2.8 KiB。

顺带补上 `list_records` 的中文标签——之前界面直接显示了 `list_records` 这个内部标识符。

---

## 部署步骤

镜像更换会清空数据库，按此顺序执行：

```bash
# 1. 拉代码，确认 deploy/.env 已有 AI_API_KEY / AI_CHAT_MODEL
# 2. 停服
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env down

# 3. 备份现有数据（即使打算丢弃，也留一份）
./deploy/scripts/backup.sh

# 4. 腾空 PG 数据卷 —— alpine 到 Debian 的 collation 不兼容，必须重建
#    改名而非 rm，留一个可立刻回滚的现场
mv /opt/shiguang/data/postgres /opt/shiguang/data/postgres.alpine-$(date +%Y%m%d-%H%M%S)
mkdir -p /opt/shiguang/data/postgres
chown 999:999 /opt/shiguang/data/postgres   # Debian 镜像的 postgres uid，不是 alpine 的 70

# 5. 只起 postgres/minio，先别起 API
#    API 启动会自动 alembic upgrade head，抢在恢复之前建表会被 restore 覆盖掉，白跑一趟
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env \
  up -d --no-build postgres minio minio-init

# 6. 恢复旧数据（要保留数据就必须在起 API 之前做）
./deploy/scripts/restore.sh backups/shiguang-backup-<时间戳>

# 7. 起全栈，API 启动时自动把 schema 升到最新
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env up -d --no-build

# 8. 核对
docker exec shiguang-postgres psql -U shiguang -d shiguang -c \
  "SELECT * FROM pg_available_extensions WHERE name='vector'"
docker stats --no-stream
curl -s https://keeptime.top/api/v1/ai/status -H "Authorization: Bearer <token>"
```

索引补齐会在 API 启动后自动开始，历史数据约一分钟内可搜。

---

## 遗留事项

按重要性排序：

1. 真机 PWA 上走一遍完整流程（桌面浏览器移动模拟已过，真机键盘弹起行为仍需确认）
2. 多模态前端入口（后端已就绪，前端还没有选图按钮）
3. 来源标签点击跳转到对应记录
4. 确认无误后删除 `data/postgres.alpine-*` 回滚目录（71M）
5. 生产数据里有一条菜谱被误存进 `crochet_projects`，属于既有数据质量问题，与本次改动无关

已完成：迁移演练（见上）、`deploy/DEPLOY.md` 迁移章节。

---

## 交付物

| 类型 | 路径 |
|------|------|
| 新建（后端） | `app/services/ai/`（client、agent、service、session、actions、prompts、tokenize、indexing、tools/、retrieval/）、`app/api/v1/endpoints/ai.py`、`app/schemas/ai.py`、`tests/test_ai.py` |
| 新建（迁移） | `alembic/versions/d1a2b3c40001_add_fulltext_search_columns.py` |
| 新建（部署） | `deploy/scripts/backup.sh`、`deploy/scripts/restore.sh` |
| 新建（前端） | `src/views/AiChatView.vue`、`src/api/ai.ts`、`src/composables/useAiChat.ts`、`src/utils/markdown.ts` |
| 修改（后端） | `core/config.py`、`core/lifespan.py`、`models/mixins.py` + 四个模型、`api/v1/router.py`、`pyproject.toml` |
| 修改（前端） | `components/AppTopBar.vue`、`router/index.ts`、`App.vue` |
| 修改（部署） | `docker-compose.prod.yml`、`nginx/snippets/shiguang-locations.conf`、`.env.production.example` |
