/** API 基地址（生产默认同源 /api/v1，避免未设 VITE_API_BASE_URL 时误连 localhost） */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api/v1'
