# Stitch UI 重新设计提示词

> 使用方式：把下面整段内容粘贴给 Stitch。
>
> 这份提示词只描述功能与设计理念，不包含当前 UI 的任何结构、布局或组件细节。

---

你是资深 iOS 产品设计师。请为一个面向移动浏览器的 H5 生活工具应用做全新 UI 设计。这个应用之后会以 PWA 形式部署到服务器，支持多端浏览器访问，并接入后端账号与跨设备数据同步。

设计目标是：让用户感觉它是一款原生 iOS App，而不是网页。

## 设计理念

- 遵循 Apple Human Interface Guidelines：清晰、从属、深度、一致性。
- 内容优先，减少装饰；视觉层级来自字号、字重与留白，而不是堆砌颜色和边框。
- 使用 Apple 系统字体栈（SF Pro / PingFang SC）。
- 移动优先，同时适配桌面浏览器。
- 遵循安全区、44pt 最小触控目标、大字号适配、深浅色模式。
- 动效克制、流畅、可中断，并支持“减少动态效果”的系统偏好。
- 覆盖空状态、加载状态、错误状态和完成反馈。

## 功能需求

1. 今日概览：汇总当天喝水、钩织、待办的关键状态，并提供进入各功能的入口。
2. 钩织记录：管理多个钩织作品；记录作品名称、线材、线色、总行数、已完成行数、备注；支持调整进度、标记完成、编辑与删除。
3. 喝水记录：设置每日饮水目标；快速记录饮水量，也支持自定义水量；可删除或修正记录；展示今日累计与最近 7 天的趋势。
4. 待办事项：创建、编辑、删除待办；设置日期；标记完成或取消完成；可按今天、全部、已完成查看。

## 交付要求

- 从信息架构开始重新设计，不沿用任何现有界面结构。
- 给出信息架构、导航方案、页面流程、视觉规范、关键页面设计以及交互说明。
- 所有可见文案使用简体中文。
- 这是真实运行的 H5，不是静态手机模型；不要画手机外壳、状态栏或灵动岛。
- 为后续接入后端账号和数据同步预留合理的信息架构。

---

## 英文版（备用）

You are a senior iOS product designer. Design a brand-new UI for a mobile-first H5 lifestyle tool that will later be deployed as a PWA, accessed from multiple browsers, and connected to a backend for accounts and cross-device sync.

Goal: it should feel like a native iOS app, not a website.

Design principles:

- Follow Apple Human Interface Guidelines: clarity, deference, depth, consistency.
- Content first, minimal decoration; hierarchy from type size, weight, and spacing rather than color and borders.
- Use the Apple system font stack (SF Pro / PingFang SC).
- Mobile-first, but also adapt to desktop browsers.
- Respect safe areas, 44pt minimum touch targets, large type support, and light/dark mode.
- Motion should be restrained, fluid, interruptible, and respect the "reduce motion" system preference.
- Cover empty, loading, error, and completion states.

Functional requirements:

1. Today overview: summarize today's water intake, crochet progress, and todos, with entry points into each feature.
2. Crochet records: manage multiple crochet projects; record project name, yarn, yarn color, total rows, completed rows, and notes; support progress updates, completion, editing, and deletion.
3. Water intake: set a daily water goal; quickly log water amounts or enter a custom amount; edit or delete records; show today's total and the last 7 days of trends.
4. Todos: create, edit, and delete todos; set a due date; mark complete or incomplete; view by today, all, or completed.

Deliverables:

- Redesign from information architecture; do not reuse any existing UI structure.
- Provide information architecture, navigation, page flows, visual system, key screens, and interaction notes.
- All visible copy must be in Simplified Chinese.
- This is a real running H5, not a static phone mockup; do not draw a device frame, status bar, or Dynamic Island.
- Leave room in the information architecture for future backend accounts and data sync.
