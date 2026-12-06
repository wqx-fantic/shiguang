/// <reference types="vite/client" />
/// <reference types="vite-plugin-pwa/client" />

/** 构建时间戳，用来确认设备上跑的是不是最新一版（PWA 容易吃到旧缓存） */
declare const __BUILD_ID__: string
