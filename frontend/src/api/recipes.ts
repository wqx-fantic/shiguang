import { api } from './client'

/** 收藏转换后的菜谱（对齐后端 RecipeRead） */
export interface ApiRecipeImage {
  index: number
  source_url: string | null
  object_key: string | null
  url: string | null
}

export interface ApiRecipeSource {
  platform?: string
  note_id?: string
  note_url?: string
  author?: string
  collected_at?: string
}

/** 菜谱结构化扩展字段（收藏后用户补充） */
export interface RecipeIngredient {
  name: string
  amount: string
}

export interface RecipePayload {
  category?: string
  timeMinutes?: number
  difficulty?: string
  servings?: number
  ingredients?: RecipeIngredient[]
  steps?: string[]
}

export const RECIPE_CATEGORIES = ['家常菜', '汤羹', '主食', '甜点', '小吃'] as const
export const RECIPE_DIFFICULTIES = ['简单', '中等', '较难'] as const

export interface ApiRecipe {
  id: string
  name: string
  description: string
  cover_url: string | null
  images: ApiRecipeImage[]
  /** 结构化扩展字段（食材/步骤/分类等，收藏后用户补充） */
  payload: Record<string, unknown>
  source: ApiRecipeSource
  created_at: string
  updated_at: string
}

export function listRecipes(): Promise<ApiRecipe[]> {
  return api.get<ApiRecipe[]>('/recipes')
}

export function createRecipe(body: { name: string; description?: string }): Promise<ApiRecipe> {
  return api.post<ApiRecipe>('/recipes', body)
}

export function getRecipe(id: string): Promise<ApiRecipe> {
  return api.get<ApiRecipe>(`/recipes/${id}`)
}

export function updateRecipe(
  id: string,
  patch: { name?: string; description?: string; payload?: RecipePayload },
): Promise<ApiRecipe> {
  return api.patch<ApiRecipe>(`/recipes/${id}`, patch)
}

export function removeRecipe(id: string): Promise<void> {
  return api.delete(`/recipes/${id}`)
}

/** 按数组下标删除菜谱图片（删除后请以最新列表为准） */
export function removeRecipeImage(recipeId: string, imageIndex: number): Promise<void> {
  return api.delete(`/recipes/${recipeId}/images/${imageIndex}`)
}
