# AI 知识库问答接入方案（统一工具调用循环）

> 版本：0.5.1  
> 更新：2026-08-21  
> 状态：**P0–P6 已上线运行**，P7 未启动；实施与上线记录见 `docs/AI知识库实施清单.md`  
> 约束：服务器内存 4G；已运行 PostgreSQL 17、Redis、MinIO、FastAPI、采集服务  
> 目标补充：**数据增长后检索不劣化**、**整套可随时迁移到其他服务器**

相对 0.5.0 的变更：

- **订正：思维链一律关闭**。0.5.0 的「带工具必须开思维链」是被限流误导得出的错误结论，
  对照实验显示两种配置工具调用准确率相同（27/27），但开启会让首字延迟慢 16 倍（§10）
- 新增 `list_records` 枚举工具：清点类问题不该走字面检索（§5.4）
- 前端补 Markdown 渲染（自写转义优先的渲染器，不引入 marked/dompurify）

相对 0.4.0 的变更（全部来自实测，非纸面调整）：

- **主力模型从 GLM-4.6V-Flash 换成 GLM-4.5-Flash**：前者免费额度限流严重，多轮工具调用跑不完；4.6V 降级为「仅带图片时使用」（§10）
- ~~带工具的请求必须开思维链~~ —— 已在 0.5.1 推翻，见上
- **索引补齐改为后台轮询**，不在业务 service 插钩子（§5.5）
- §14 待确认项已全部结论化

相对 0.3.0 的变更：

- 把「上 pgvector」拆成两件成本曲线不同的事：**镜像迁移提前到 P0**（成本随时间上涨），**向量启用仍然推迟**（成本恒定）
- 新增 §6 检索性能：索引策略与分级阈值
- 新增 §7 可迁移性：迁移单元、迁移政策、需要补的备份脚本
- 明确三个「现在必须留、将来免返工」的接缝

---

## 1. 背景与目标

「生活工坊」已有菜谱、钩织、记万物、待办、饮水、项目文档等数据，目标是提供一个 AI 对话入口，覆盖三类需求：

| 需求 | 例子 |
|------|------|
| 日常对话 | 「帮我想个周末的菜单思路」 |
| 检索知识库 | 「有没有清淡的汤类菜谱」「我上周日记里写了什么」 |
| 简单 agent 任务 | 「把这个菜谱加到今天的待办」「汇总这周饮水情况并给建议」 |

关键认识：**这三类不是三个系统，是同一个工具调用循环的三种表现** —— 没调工具就是聊天，调了读工具就是检索，调了写工具就是 agent。因此不单独建「RAG 模块」再挂「Agent 模块」。

两条非功能目标同等重要：数据量涨上去检索不能卡；整套东西要能搬到别的服务器。

---

## 2. 方案选型结论

| 路线 | 结论 |
|------|------|
| **嵌入现有 FastAPI 的工具调用循环（本方案）** | ✅ 选定：零新进程、复用现有 repository 与鉴权 |
| 纯向量 RAG | ❌ 结构化数据走向量召回弱于 SQL |
| 独立向量数据库（Milvus / Qdrant 等） | ❌ 新增常驻进程；且**可迁移性差于 pgvector**（见 §7） |
| MaxKB / Dify / RAGFlow / AnythingLLM | ❌ 同机否决：官方最低 4–16GB |
| 本地 LLM 生成 | ❌ 4G 放不下可用质量的模型（7B Q4 约 4.5G） |

**内存预算（4G，现有栈约占 1.3G）**

| 项 | 额外内存 |
|----|----------|
| 本方案（jieba + 云端 API，无常驻模型） | ~50–100MB |
| pgvector 扩展（启用后） | 无新进程；HNSW 建索引时吃 `maintenance_work_mem` |
| 本地 embedding 模型 | 不装（同时也是可迁移性的考量，见 §7） |

---

## 3. 总体架构

```
前端对话面板
    │  POST /api/v1/ai/chat   (SSE 流式)
    ▼
业务后端 FastAPI（:8000）
    │
    └─ Agent Loop（最多 5 步）
         ├─ GLM-4.6V-Flash + tools
         ├─ 读工具 ──► Retriever 接口（FTS 实现；将来 + 向量实现）
         ├─ 写工具 ──► 现有 service 层（前端二次确认后才执行）
         ├─ 会话历史 ──► Redis（复用 app/core/cache.py，设 TTL）
         └─ 终止：模型不再请求工具 / 触达步数上限
                    │
                    ▼
             PostgreSQL 17 + pgvector 扩展就位（向量列按需再建）
```

### 循环约束

- **步数上限 5**，超出则带已有结果强制收尾，避免免费额度被打空
- **写工具不在循环内直接落库**：模型产出「意图 + 参数」，前端确认后才调真实 service
- **所有工具强制注入 `user_id`**，服务端从 JWT 取，不接受模型传入
- **所有工具的 `limit` 服务端封顶**，防止模型要 1000 条把上下文和数据库一起拖垮

---

## 4. 工具清单

工具**按业务模块暴露，不按检索技术暴露**。模型不需要知道向量或全文的存在，`search_journal` 内部自行决定走时间范围 SQL、全文还是（将来的）向量。更换检索实现不必改 prompt。

### 读工具

| 工具 | 参数 | 落到 | 主路径 |
|------|------|------|--------|
| `search_recipes` | query, tags, limit | `recipe_repo` | L1 SQL + L2 |
| `search_crochet` | query, limit | `crochet_repo` | L1 SQL + L2 |
| `list_todos` | status, due_before | `todo_repo` | L1 SQL |
| `get_water_stats` | date_from, date_to | `water_repo` | L1 SQL 聚合 |
| `search_journal` | query, kinds, date_from, date_to | `journal_repo` | L1 SQL + L2 |
| `get_journal_stats` | kind, date_from, date_to | `journal_repo` | L1 SQL 聚合，**敏感 kind 唯一入口** |
| `search_docs` | query | 文档表 | L2（将来 L3） |

`search_journal` 的 `kinds` 在服务端过滤白名单，`period` / `intimacy` 不在白名单内，模型传了也会被剔除。

### 写工具（均需前端确认）

| 工具 | 落到 |
|------|------|
| `create_todo` | `todo_service` |
| `add_water_log` | `water_service` |
| `create_journal_entry` | `journal_service`（仅 `diary`） |

---

## 5. 检索层与向量的取舍

### 5.1 镜像迁移：提前做（P0）

「上 pgvector」实际是两件成本曲线不同的事，必须分开决策：

| 动作 | 成本曲线 | 安排 |
|------|----------|------|
| 换 `postgres:17-alpine` → `pgvector/pgvector:pg17` | **随数据量与依赖程度单调上涨**（带停机的数据迁移） | **P0 现在做** |
| `CREATE EXTENSION vector` + 建向量列 + 跑 embedding | 基本恒定，可不停机 | 推迟到 P7 |

alpine 是 musl、Debian 是 glibc，collation 规则不同，**不能原地换镜像复用数据目录**。当前数据不重要，可直接重建；若日后再迁必须走 `pg_dump` / `pg_restore`。

提前换镜像的收益：把唯一会涨价的迁移从关键路径上摘掉。之后任何时候想启用向量，一条 `CREATE EXTENSION` 加一次 Alembic 迁移即可，零停机。

> ⚠️ `CREATE EXTENSION vector` **必须写在 Alembic 迁移里**，不能放 `deploy/postgres/init/`。init 目录下的 SQL 只在空数据卷首次启动时执行，换服务器或已有数据时不会运行 —— 这是个静默的可迁移性陷阱。

### 5.2 L1 SQL —— 主力

多数问句本质是结构化查询：「清淡的汤类」是 tags 过滤，「上周日记」是时间范围。复用现有 repository，命中即返回整条业务记录，不切块。

### 5.3 L2 Postgres 全文检索 —— 补充

摄取时用 Python jieba 分词写入 `tsvector` 列，避免在镜像里编译 `pg_jieba`。

> ⚠️ **查询侧也必须用同一套 jieba 分词构造 `tsquery`**。只在摄取侧分词会导致分词边界不一致、召回莫名缺失。

### 5.4 L3 向量 —— 基座就位，功能推迟

**推迟理由**：个人应用，菜谱 / 钩织 / 记万物合计预计几千条以内，项目文档仅 6 个 Markdown。这个量级 L1 + L2 足够。

另有一个常被忽略的因素：**128K 上下文在小规模下可以替代召回**。「我最近情绪怎么样」与其做向量 top-k，不如 SQL 取最近 30 天日记全文塞进上下文让模型通读 —— 一年日记约十几万字，时间范围一限就装得下，且比 top-k 截断更准，因为模型看到的是完整时间线而非碎片。向量真正不可替代的场景是「候选集大到塞不进上下文，且无法用结构化条件缩小」。

**FTS 确实做不到的**（不淡化）：

- 同义改写：「减脂」查不到标着「低卡」的菜谱
- 概念聚合：「我最近是不是压力有点大」—— 日记里从未出现「压力」二字
- 模糊回忆：用户记不清确切用词

**启用触发条件**（满足任一即执行 P7）：

- 出现**稳定复现**的「语义明显相关但查不到」，且同义词表解决不了
- 引入外部长文档导入，文档量过百
- 用户从 1–2 人涨到十几人，候选集无法靠 `user_id` + 时间范围压小

### 5.5 现在必须留的三个接缝

推迟向量的真实风险不是「以后装不上」，是「以后要返工」。以下三处现在不留口子，将来就得改动已跑起来的代码。合计约两三小时，换向量纯增量接入。

1. **检索接口**：定义 `Retriever.search(query, filters) -> [Hit]`，FTS 只是第一个实现。禁止让 `search_journal` 直接就是一句 SQL。将来加向量是新增实现 + 融合层，不动工具契约与 prompt。
2. **摄取钩子**：设计成「记录写入/更新时重算该条的派生索引产物」，而非「写 tsvector」。FTS 本身也需要这个钩子和历史回填脚本，将来 embedding 挂进同一处，回填脚本可复用。
3. **`Hit` 结构带 `source` 与 `score`**：单路召回时看着多余，两路融合（RRF）时若缺这两个字段，融合层就得往下改。

> **实施调整（第 2 条）**：钩子最终没有插进各业务 service，改成后台轮询补齐。
> 插钩子要改菜谱、钩织、待办、记万物四条写路径，漏掉任何一处都是**静默的检索缺失**——
> 搜不到但不报错，排查成本极高。改用 `search_synced_at < updated_at` 的判定后，
> 业务代码零改动，最坏情况只是延迟一分钟可搜。历史回填与增量补齐是同一段代码，天然幂等。
> 实现见 `backend/app/services/ai/indexing.py`，embedding 将来挂同一个 sweeper。

---

## 6. 检索性能：数据涨了不卡

### 6.1 必须建的索引

| 对象 | 索引 | 说明 |
|------|------|------|
| `tsvector` 列 | **GIN** | 不建就是全表顺序扫，FTS 形同虚设。这是 §6 里唯一「不做就一定出问题」的一条 |
| 各表 `(user_id, ...)` | 复合 + 部分索引 | 沿用现有 `postgresql_where=text("deleted_at IS NULL")` 模式，软删数据不进索引 |
| 时间范围查询 | `(user_id, record_date)` | `journal_records` 已有 `idx_journal_user_date` |
| 向量列（启用后） | **HNSW** | 优于 IVFFlat：无需预训练、增量写入友好、召回/延迟更好 |

### 6.2 向量启用时的容量控制

- **优先选较低维度**：索引大小与检索耗时随维度线性增长。若 embedding 模型支持降维，选够用的最小维度
- **考虑 `halfvec`**（pgvector ≥ 0.7 的 float16）：存储与索引减半，召回损失通常可忽略
- **维度一旦建列即锁定**，更换模型需重建，须在启用前定死并写进迁移
- HNSW 建索引吃 `maintenance_work_mem`，4G 机器上建索引前临时调高、建完调回

### 6.3 通用手段

- **工具 `limit` 服务端封顶**，模型不能索要任意条数
- **Redis 缓存两层**：查询结果短 TTL；**embedding 结果长 TTL**（同一句话反复问不必重复调 API，省额度也省延迟）
- 工具实现避免 N+1，一次查询取全字段

### 6.4 分级阈值

| 数据量 | 策略 | 预期 |
|--------|------|------|
| < 1 万条 | L1 + L2（GIN） | 毫秒级，当前阶段 |
| 1 万 – 10 万条 | 补 L3 + HNSW；收紧默认 limit | 仍在单机 PG 舒适区 |
| > 10 万条 / 多用户 | 评估分区表、只读副本；此时应已换更大机器 | 超出本方案设计目标 |

个人应用正常增长下，多年内落在前两档。

---

## 7. 可迁移性：随时搬到别的服务器

### 7.1 选型本身就是迁移决策

- **选 pgvector 而非独立向量库**：向量数据与业务数据在同一个 PG 实例里，迁移只有一个数据源，`pg_dump` 一并带走。用 Milvus / Qdrant 则要多维护一套存储、一套备份、一套版本兼容
- **pgvector 在托管 PG 上普遍可用**（RDS、阿里云 RDS、Supabase、Neon 等），将来若要从自建 PG 换成托管服务，不需要改架构
- **不驻留本地模型**：embedding 与推理都在云端，迁移时不必搬运 GB 级权重，新机器也不需要预热

### 7.2 迁移单元清单

| 单元 | 位置 | 迁移方式 |
|------|------|----------|
| 业务数据 | PostgreSQL | `pg_dump -Fc` → `pg_restore` |
| 对象存储 | MinIO `${DATA_DIR}/minio` | `mc mirror` 到新实例 |
| 配置与密钥 | `deploy/.env` | 手工带走，改域名相关项 |
| Schema 版本 | Alembic 迁移 | ✅ 已在版本控制内，新机器 `alembic upgrade head` |
| Redis | `${DATA_DIR}/redis` | **不需要迁移**，全是缓存与会话，可丢弃重建 |

### 7.3 迁移政策

- **永远走 `pg_dump` / `pg_restore`，不复制 PG 数据目录。** 跨机器的 glibc 版本或镜像基底差异会让文本索引排序失准，症状隐蔽（查询少量结果而非报错）
- **Schema 变更一律走 Alembic**，包括 `CREATE EXTENSION`。不依赖 `postgres/init/`（只在空卷首启生效）
- **换域名只改 `.env`**：`STORAGE_PUBLIC_BASE_URL` / `STORAGE_ENDPOINT_URL` 当前已是域名形式（`https://keeptime.top/storage`），不是 IP，这点已经是对的，保持住

### 7.4 需要补的东西

`deploy/scripts/` 现有 `deploy-from-local.sh` / `package.sh` / `remote-install.sh`，**没有备份与恢复脚本** —— 这是「随时可迁移」最大的缺口。需补：

- `backup.sh`：PG dump + MinIO mirror + `.env` 打成一个带时间戳的包
- `restore.sh`：在空机器上从该包还原
- 迁移演练：至少在本机跑通一次 restore，否则备份等于没有

这两个脚本与 AI 功能无关，但既然「随时可迁移」是硬目标，应与 P0 一并完成。

---

## 8. 知识来源与隐私分级

| 知识源 | 是否入库 | 路径 | 说明 |
|--------|----------|------|------|
| 菜谱 | ✅ | L1 + L2 | 含图片 URL，可图文并答 |
| 钩织记录 | ✅ | L1 + L2 | 图解 URL 交给多模态 |
| 待办 / 饮水 | ✅ | L1 | 以聚合统计为主 |
| 项目文档 | ✅ | L2 | 全量摄取 |
| 小红书采集笔记 | ✅ | L1 + L2 | 与菜谱、钩织同源 |
| 记万物 `diary` | ✅ | L1 + L2 | 正文可检索 |
| 记万物 `water` / `todo` | ✅ | L1 | 与主表同源 |
| 记万物 `period` / `intimacy` | ⚠️ **仅聚合** | 只走 `get_journal_stats` | **原文永不出库** |

### 敏感记录的处理

`journal_records.kind` 取值见 `backend/app/services/journal_service.py` 的 `CALENDAR_KIND_ORDER`：`diary / water / todo / period / intimacy`。经期与亲密关系记录属于 PIPL 定义的敏感个人信息。

一条技术事实决定了方案边界：**本地 embedding 只能保护索引环节，保护不了生成环节** —— 回答时必须把命中原文发给云端 LLM。要彻底本地化只能跑本地 LLM，而 4G 放不下可用质量的模型。因此「原文不出域」与「云端问答」不可兼得。

折中：**敏感 kind 只暴露聚合工具**。

- 「这个月经期几天」「周期是否规律」→ `get_journal_stats` 在后端算完，**只把数字和结论标签发给模型**
- 原文、`payload`、`summary` 一律不进 prompt，也不进 `tsvector`
- **摄取任务显式跳过这两类 kind**，而非依赖查询时过滤兜底

---

## 9. 基建改造清单

| 项 | 现状 | 需要做 |
|----|------|--------|
| PG 镜像 | `postgres:17-alpine`，不含 pgvector | **P0 换 `pgvector/pgvector:pg17`**（数据可重建） |
| 容器内存上限 | ❌ 无任何 `mem_limit` / `deploy.resources` | 各服务设上限，避免单容器拖垮整机 |
| PG 参数 | 默认 | 按 4G 调 `shared_buffers`；建 HNSW 前临时调 `maintenance_work_mem` |
| 备份 / 恢复 | ❌ 无脚本 | 补 `backup.sh` / `restore.sh` 并演练 |
| 后端依赖 | 干净（httpx / redis / sqlalchemy） | **只加 `jieba`**；不引 LangChain |
| 智谱 Key | 无 | 服务端环境变量，前端不可见 |
| 会话存储 | Redis 已在用 | 复用 `app/core/cache.py`，设 TTL |

---

## 10. 技术组件选型

| 组件 | 选型 | 状态 |
|------|------|------|
| 对话与工具调用 | **GLM-4.5-Flash** | ✅ 已实施：免费、稳定、原生 Function Calling |
| 图片理解 | **GLM-4.6V-Flash**（仅消息带图时，且不挂工具） | ✅ 已实施 |
| 业务检索 | 现有 FastAPI repository | ✅ 已实施 |
| 全文检索 | PostgreSQL FTS + jieba 双侧分词 + GIN | ✅ 已实施 |
| 会话历史与缓存 | Redis | ✅ 已有 |
| 多模态 | 命中带图时传 MinIO 图片 URL（非二进制） | 后端就绪，前端入口未做 |
| 向量存储 | pgvector（扩展 P0 就位，列与索引 P7 再建） | ⏸ |
| Embedding | 智谱 embedding API | ⏸ 随 P7 启用 |
| 本地 embedding | 不装 | 兼顾内存与可迁移性 |

### 10.1 模型选型：两条推翻原方案的实测结论

**GLM-4.6V-Flash 不能当主力。** 0.4.0 版基于官方文档选它（免费 + 128K + 视觉 + 原生工具调用）。实测发现免费额度下限流极其严重：连续请求大面积返回 `1305 该模型当前访问量过大` 与 HTTP 429，一次需要两三轮工具调用的问答几乎跑不完。改用 GLM-4.5-Flash 后同样的测试集零限流。

因此分工调整为：文本与工具调用走 `glm-4.5-flash`，只有消息带图片时才切 `glm-4.6v-flash`，且此时不挂工具——视觉请求本来就只需要单轮，挂上工具反而放大限流概率。

**思维链一律关闭（v0.5.1 订正）。** 0.5.0 曾断言「带工具必须开思维链，关掉后模型拒绝调用任何工具」。**该结论错误**，已推翻。

它是被限流误导得出的：当时 `1305 模型访问量过大` 频发，模型返回的降级内容被读成「拒绝调用工具」，而那几次恰好都开着思维链，于是把「能用」错误归因给了思维链。样本个位数，且没有做对照实验。

2026-08-21 在生产网络上补做了对照（9 类问题 × 3 次 × 两种配置，使用真实工具 schema 与线上系统提示词）：

| 配置 | 行为正确率 | 平均首字 |
|------|-----------|---------|
| `thinking: disabled` | **27/27** | **0.32s** |
| `thinking: enabled` | 27/27 | 5.23s（最差 24.3s）|

两种配置选中的工具完全一致、全部正确，覆盖读工具、写工具与敏感数据聚合。思维链不影响工具调用，只把首字延迟放大 16 倍。

还有一个反直觉的点：**省略 `thinking` 字段会落到服务端默认值（开启），比显式写 `enabled` 还慢**（实测首字 4.15s vs 1.84s），所以必须显式下发 `disabled`，不能靠省略。

现在的规则：`AISettings.enable_thinking` 默认 `False`，`ZhipuClient._payload` 无条件下发 `thinking: {"type": "disabled"}`，带不带工具都一样。留成配置开关是为了换模型时能直接复测。`reasoning_content` 一概丢弃，不下发前端。

> 方法论教训：归因前先固定变量。当时应当同一问题、同一提示词，只切换 `thinking` 跑多轮对照，而不是拿两次不同条件下的运行结果下结论。

**限流应对：** 客户端对 429 与 `1305` 做指数退避重试（带抖动，最多 2 次）。抖动是必要的——多个会话同时重试会再次撞上限流。

---

## 11. 实施路线图

| 阶段 | 内容 | 状态 |
|------|------|------|
| **P0** | 换 `pgvector/pgvector:pg17`（不建向量列）+ `mem_limit` + `backup.sh`/`restore.sh` | ✅ 代码完成，⚠️ 迁移演练待做 |
| P1 | 会话骨架：`POST /api/v1/ai/chat` + GLM 直连 + Redis 会话 | ✅ |
| P2 | 读工具 + **§5.5 的 Retriever 接口与 Hit 结构** | ✅ 五个读工具 |
| P3 | L2 全文：jieba 双侧分词 + tsvector + **GIN 索引** + 补齐任务 | ✅（`docs/*.md` 摄取未做，理由见实施清单）|
| P4 | `get_journal_stats` 聚合工具 + 敏感 kind 白名单与摄取跳过 | ✅ |
| P5 | 写工具 + 前端二次确认交互 | ✅ `create_todo` / `log_water` |
| P6 | 前端对话面板 + 多模态图文回答 | ✅ 面板完成；多模态后端就绪、前端入口未做 |
| P7 | （按触发条件）向量：`CREATE EXTENSION` + 向量列 + HNSW + embedding 摄取 + 融合 | ⏸ 未启动 |

**里程碑**

- **M0（约 1 天，P0）**：可迁移性与内存兜底就位，向量基座就位
- **M1（约 1.5 天，P1–P2）**：能对话、能查菜谱钩织待办饮水。此时即可判断该功能是否值得继续投入
- **M2（约 1 周，P3–P6）**：全库检索 + agent 写操作 + 完整前端

P1 放在 P0 之后、其余之前，是为了用半天成本验证产品形态，而不是先堆检索基建。

---

## 12. 开源项目：只参考实现，不部署

| 仓库 | 可借鉴 |
|------|--------|
| [li-xiu-qi/U-PG-RAG](https://github.com/li-xiu-qi/U-PG-RAG) | FastAPI + pgvector + 中文分词 + MinIO 混合检索 |
| [voidkey/vectoria](https://github.com/voidkey/vectoria) | FastAPI + pgvector + OpenAI 兼容 API（智谱可走兼容协议） |
| [youngjoey-ai/tracerag](https://github.com/youngjoey-ai/tracerag) | 向量 + BM25 + RRF 融合、Redis 缓存 |
| [danny-avila/rag_api](https://github.com/danny-avila/rag_api) | 低内存下的 embedding batch 控制；勿引入 LangChain 全家桶 |

---

## 13. 合规与隐私

| 项 | 措施 |
|----|------|
| 经期 / 亲密记录 | 原文不入 `tsvector`、不进 prompt；仅聚合数值可用（§8） |
| 用户隔离 | 所有工具由服务端从 JWT 注入 `user_id`，不接受模型传参 |
| 数据出域 | 只发送本轮命中的记录片段，不整库上传 |
| 图片 | 发送 URL 而非二进制；MinIO 私有桶需临时授权或走代理 |
| 写操作 | 一律经前端二次确认，模型不能直接落库 |
| Key 管理 | 智谱 Key 存服务端环境变量 |

---

## 14. 待确认事项

- [x] 智谱开放平台 API Key 已配置到 `deploy/.env`（`AI_API_KEY`）
- [x] 架构：统一工具调用循环（对话 / 检索 / agent 三合一）
- [x] 记万物：全量纳入；`period` / `intimacy` 仅聚合工具
- [x] pgvector：镜像 P0 提前换，向量功能推迟到 P7
- [x] 当前数据可重建，P0 换镜像不需保数据
- [x] 限流实测：GLM-4.6V-Flash 免费额度不可用于多轮，已换 GLM-4.5-Flash（§10.1）
- [x] AI 对话入口：顶栏右侧图标 + `/ai` 独立路由（不动底栏配置，也不加悬浮球——刚修完的底栏贴边问题不宜再引入浮层）
- [x] 写操作确认：气泡内联确认卡片
- [ ] 智谱 embedding 模型名、维度、是否支持降维（P7 建列前锁定，影响索引大小与检索延迟）
- [ ] ⚠️ **迁移演练尚未执行**——`backup.sh`/`restore.sh` 已写好并通过语法检查，但没在干净机器上跑通过一次完整还原

---

## 15. 参考

- [智谱 GLM-4.6V-Flash 官方文档](https://docs.bigmodel.cn/cn/guide/models/free/glm-4.6v-flash)
- [pgvector](https://github.com/pgvector/pgvector)
- 本项目：`docs/后端设计文档.md`、`docs/小红书数据采集集成方案.md`、`deploy/DEPLOY.md`
- 相关代码：`backend/app/repositories/`、`backend/app/services/journal_service.py`、`backend/app/core/cache.py`
