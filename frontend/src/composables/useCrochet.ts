import { computed, ref } from 'vue'
import {
  createCrochetProject,
  getCrochetProject,
  listCrochetProjects,
  removeCrochetProject,
  updateCrochetProject,
} from '../api/crochet'
import {
  mapCrochetCreate,
  mapCrochetPatch,
  mapCrochetProject,
  mapCrochetProjectDetail,
} from '../api/mappers'
import type { CrochetProject, CrochetStatus } from '../types'

/** 模块级单例：钩织列表/详情共享同一份状态 */
const apiProjects = ref<CrochetProject[]>([])
const loaded = ref(false)
const loading = ref(false)

const statusLabels: Record<CrochetStatus, string> = {
  draft: '草稿',
  in_progress: '进行中',
  completed: '已完成',
  archived: '已归档',
}

export function useCrochet() {
  const projects = computed<CrochetProject[]>(() => apiProjects.value)

  const activeProject = computed(
    () => projects.value.find((p) => p.status === 'in_progress') ?? null,
  )

  function getProject(id: string) {
    return projects.value.find((p) => p.id === id) ?? null
  }

  async function refresh(status?: CrochetStatus) {
    loading.value = true
    try {
      const res = await listCrochetProjects({ status, limit: 50 })
      apiProjects.value = res.items.map(mapCrochetProject)
      loaded.value = true
    } catch (error) {
      console.error('[crochet] refresh failed', error)
    } finally {
      loading.value = false
    }
  }

  async function ensureLoaded() {
    if (loaded.value) return
    await refresh()
  }

  async function loadProject(id: string) {
    try {
      const detail = await getCrochetProject(id)
      const mapped = mapCrochetProjectDetail(detail)
      const idx = apiProjects.value.findIndex((p) => p.id === id)
      const prev = idx >= 0 ? apiProjects.value[idx] : null
      const merged = {
        ...mapped,
        ...(prev?.totalRows !== undefined ? { totalRows: prev.totalRows } : {}),
        ...(prev?.doneRows !== undefined ? { doneRows: prev.doneRows } : {}),
      }
      if (idx >= 0) apiProjects.value[idx] = merged
      else apiProjects.value.unshift(merged)
    } catch (error) {
      console.error('[crochet] load project failed', error)
    }
  }

  async function addProject(
    input: Omit<CrochetProject, 'id' | 'updatedAt' | 'images'> & { images?: string[] },
  ) {
    const optimistic: CrochetProject = {
      ...input,
      images: input.images ?? [],
      id: `tmp-${Date.now()}`,
      updatedAt: new Date().toISOString(),
    }
    apiProjects.value.unshift(optimistic)
    try {
      const created = await createCrochetProject(mapCrochetCreate(input))
      const mapped = { ...mapCrochetProject(created), images: optimistic.images }
      const idx = apiProjects.value.findIndex((p) => p.id === optimistic.id)
      if (idx >= 0) apiProjects.value[idx] = mapped
      else apiProjects.value.unshift(mapped)
    } catch (error) {
      apiProjects.value = apiProjects.value.filter((p) => p.id !== optimistic.id)
      console.error('[crochet] create failed', error)
    }
  }

  async function updateProject(id: string, patch: Partial<CrochetProject>) {
    const idx = apiProjects.value.findIndex((p) => p.id === id)
    if (idx < 0) return
    const previous = apiProjects.value[idx]
    apiProjects.value[idx] = {
      ...previous,
      ...patch,
      updatedAt: new Date().toISOString(),
    }
    try {
      const updated = await updateCrochetProject(id, mapCrochetPatch(patch))
      const mapped = mapCrochetProject(updated)
      // 保留本地废弃圈数字段（后端无对应列，避免乐观更新后被抹掉）
      const totalRows = patch.totalRows ?? previous.totalRows
      const doneRows = patch.doneRows ?? previous.doneRows
      apiProjects.value[idx] = {
        ...mapped,
        images: apiProjects.value[idx].images,
        ...(totalRows !== undefined ? { totalRows } : {}),
        ...(doneRows !== undefined ? { doneRows } : {}),
      }
    } catch (error) {
      apiProjects.value[idx] = previous
      console.error('[crochet] update failed', error)
    }
  }

  async function removeProject(id: string) {
    const removed = apiProjects.value.find((p) => p.id === id)
    apiProjects.value = apiProjects.value.filter((p) => p.id !== id)
    try {
      await removeCrochetProject(id)
    } catch (error) {
      if (removed) apiProjects.value.unshift(removed)
      console.error('[crochet] remove failed', error)
    }
  }

  return {
    projects,
    activeProject,
    getProject,
    addProject,
    updateProject,
    removeProject,
    refresh,
    ensureLoaded,
    loadProject,
    loading,
    statusLabels,
  }
}
