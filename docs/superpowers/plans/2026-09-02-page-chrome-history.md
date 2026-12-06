# 顶栏统一 + 助手历史 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 各主页面共用一套大标题 / 玻璃顶栏，右侧一个主操作；助手历史改为底部列表。

**Architecture:** 壳层用单例 `usePageChrome` 登记当前页主操作和可选的对话区滚动。`PageTitle` 与 `AppCompactNav` 都读这份登记。助手历史复用 `ActionSheet`。

**Tech Stack:** Vue 3 + 现有 ActionSheet / PageTitle / AppCompactNav

## Global Constraints

- 不改底栏顺序、`/ai` 路由、登录落点、记万物四类记录。
- 玻璃条右侧禁止再放「助手」。
- 历史从底部进、回底部出；不要左抽屉。
- 不提交 git，除非用户再要求。

---

### Task 1: 页眉登记

**Files:**
- Create: `frontend/src/composables/usePageChrome.ts`
- Modify: `frontend/src/components/PageTitle.vue`
- Modify: `frontend/src/components/AppCompactNav.vue`
- Modify: `frontend/src/App.vue`

**Interfaces:**
- Produces: `PageChromeAction`, `usePageChrome()`, `usePageAction()`, `useOverlayCompactScroll()`

- [x] 实现登记、统一渲染、助手页用对话滚动驱动玻璃条
- [ ] 浏览器确认各页右上角与玻璃条是同一操作

### Task 2: 历史底部列表

**Files:**
- Modify: `frontend/src/composables/useAiChat.ts`（导出 `conversationId`）
- Modify: `frontend/src/components/AiChatPanel.vue`

- [x] 去掉左抽屉，改 ActionSheet；按今天 / 昨天 / 更早分组
- [ ] 浏览器确认能打开旧会话、能新建

### Task 3: 各页接上主操作

**Files:**
- Modify: `frontend/src/views/JournalView.vue`
- Modify: `frontend/src/views/CrochetView.vue`
- Modify: `frontend/src/views/TodoView.vue`
- Modify: `frontend/src/views/RecipeView.vue`

- [x] 记万物顶栏只留「记录」；今天 / 筛选下到月历上方
- [x] 钩织 / 待办 / 菜谱登记「新建」
- [ ] 从登录走助手 → 历史 → 记万物 → 再回助手
