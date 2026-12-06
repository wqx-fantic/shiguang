import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import AiChatView from '../views/AiChatView.vue'
import CollectionView from '../views/CollectionView.vue'
import CollectionDetailView from '../views/CollectionDetailView.vue'
import WaterView from '../views/WaterView.vue'
import TodoView from '../views/TodoView.vue'
import JournalView from '../views/JournalView.vue'
import JournalEntryDetailView from '../views/JournalEntryDetailView.vue'
import InspirationView from '../views/InspirationView.vue'
import ModuleSearchView from '../views/ModuleSearchView.vue'
import LoginView from '../views/LoginView.vue'
import MoreView from '../views/MoreView.vue'
import { AI_TAB, MORE_TAB, TAB_REGISTRY, isAppEntryPath } from '../config/tabs'
import { useAuth } from '../composables/useAuth'
import { useTabConfig } from '../composables/useTabConfig'

const tabPaths = [...TAB_REGISTRY.map((t) => t.to), AI_TAB.to, MORE_TAB.to]

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
    { path: '/ai', name: 'ai', component: AiChatView, meta: { tab: true } },
    { path: '/', name: 'entry', component: AiChatView, meta: { appEntry: true } },
    { path: '/today', name: 'home', component: HomeView, meta: { tab: true } },
    { path: '/inspiration', name: 'inspiration', component: InspirationView, meta: { tab: true } },
    { path: '/collection', name: 'collection', component: CollectionView, meta: { tab: true } },
    {
      path: '/collection/:id',
      name: 'collection-detail',
      component: CollectionDetailView,
      meta: { hideTabBar: true },
    },
    // 旧路由兼容
    { path: '/crochet', redirect: { path: '/collection', query: { kind: 'crochet' } } },
    {
      path: '/crochet/:id',
      redirect: (to) => `/collection/${to.params.id}`,
    },
    { path: '/recipe', redirect: { path: '/collection', query: { kind: 'recipe' } } },
    {
      path: '/recipe/:id',
      redirect: (to) => `/collection/${to.params.id}`,
    },
    { path: '/water', name: 'water', component: WaterView, meta: { tab: true } },
    { path: '/journal', name: 'journal', component: JournalView, meta: { tab: true } },
    {
      path: '/journal/entry/:id',
      name: 'journal-entry',
      component: JournalEntryDetailView,
      meta: { hideTabBar: true },
    },
    { path: '/todo', name: 'todo', component: TodoView, meta: { tab: true } },
    { path: '/more', name: 'more', component: MoreView, meta: { tab: true } },
    {
      path: '/search/:module(crochet|recipe)',
      redirect: (to) => ({
        path: '/search',
        query: { kind: String(to.params.module) },
      }),
    },
    {
      path: '/search',
      name: 'module-search',
      component: ModuleSearchView,
      meta: { hideTabBar: true, hideAppChrome: true },
    },
  ],
  scrollBehavior(to, from) {
    if (tabPaths.includes(to.path) && from.path && tabPaths.includes(from.path)) {
      return false
    }
    return { top: 0 }
  },
})

async function enterApp(currentPath: string) {
  await useTabConfig().ensureLoaded()
  if (currentPath === AI_TAB.to) return true
  return { path: AI_TAB.to, replace: true }
}

router.beforeEach(async (to) => {
  const auth = useAuth()
  if (!auth.ready.value) await auth.bootstrap()

  if (auth.isLoggedIn.value) {
    if (to.path === '/login' || isAppEntryPath(to.path) || to.meta.appEntry) {
      return enterApp(to.path)
    }
    return true
  }

  if (to.meta.public) return true
  return { path: '/login', query: { redirect: to.fullPath } }
})

export default router
