/**
 * 主屏幕 PWA 的视口适配。
 *
 * iOS standalone 有个老毛病：状态栏样式为 black-translucent 时，布局视口原点留在
 * y=0（内容压到状态栏底下），高度却按「屏幕高 - 状态栏高」算。实测 iPhone 上
 * innerHeight 793 / screen.height 852，屏幕底部正好空出 59px 且不属于布局视口，
 * 网页画不进去 —— 底栏用 fixed、dvh、padding 还是 visualViewport 都贴不了底。
 * 根治办法是把状态栏样式换成 default（见 index.html），让视口从状态栏下方起算。
 *
 * 不用 visualViewport.height 撑壳：iOS standalone 下它取自 unobscured content rect，
 * 已经扣掉了 Home 指示条那条安全区，拿来当壳高会凭空矮一截。
 */

const COVER_VIEWPORT =
  'width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover'

export interface SafeAreaInsets {
  top: number
  right: number
  bottom: number
  left: number
}

export interface ViewportMetrics {
  buildId: string
  standalone: boolean
  displayModeMatches: boolean
  navigatorStandalone: boolean | null
  insets: SafeAreaInsets
  innerHeight: number
  clientHeight: number
  screenHeight: number
  visualViewportHeight: number | null
  bottomGap: number
  viewportMeta: string
  statusBarStyle: string
  appHostBottom: number | null
  tabBarBottom: number | null
}

function isStandalone(): boolean {
  const legacy = (window.navigator as Navigator & { standalone?: boolean }).standalone
  return (
    window.matchMedia?.('(display-mode: standalone)').matches ||
    window.matchMedia?.('(display-mode: fullscreen)').matches ||
    legacy === true
  )
}

/** env() 只能靠探针元素量：CSS 变量里存的是未求值的 env() 表达式 */
export function readSafeAreaInsets(): SafeAreaInsets {
  const probe = document.createElement('div')
  probe.style.cssText =
    'position:fixed;top:0;left:0;width:0;height:0;visibility:hidden;pointer-events:none;' +
    'padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left);'
  document.body.appendChild(probe)
  const s = getComputedStyle(probe)
  const insets = {
    top: parseFloat(s.paddingTop) || 0,
    right: parseFloat(s.paddingRight) || 0,
    bottom: parseFloat(s.paddingBottom) || 0,
    left: parseFloat(s.paddingLeft) || 0,
  }
  probe.remove()
  return insets
}

/**
 * 强制 viewport meta 带上 viewport-fit=cover 并压成单行。
 * 除了兜住 HTML 里写漏的情况，也能让 WebKit 重新解析一次 —— 服务端发的
 * meta 是折行写的，属性值里带换行和缩进，重写成单行可以排除解析差异。
 */
function ensureCoverViewport() {
  let meta = document.querySelector<HTMLMetaElement>('meta[name="viewport"]')
  if (!meta) {
    meta = document.createElement('meta')
    meta.name = 'viewport'
    document.head.appendChild(meta)
  }
  if (meta.content.trim().replace(/\s+/g, ' ') !== COVER_VIEWPORT) {
    meta.content = COVER_VIEWPORT
  }
}

/**
 * 布局视口底边离物理屏幕底边还差多少 —— 这才是「底栏贴不贴底」的判据。
 *
 * 上安全区不为 0，说明系统把状态栏那块也交给了网页，视口原点就在 y=0，
 * 视口高度缺的那部分必然落在屏幕底部。上安全区为 0 时视口是从状态栏下方起算的，
 * 高度虽然同样小于屏幕高，底边却本来就贴着屏幕底，不算问题。
 *
 * 之前这里错在只要底安全区不为 0 就判定一切正常：真机上底安全区确实有 34px，
 * 掩盖了顶部那 59px 的亏空。
 */
function bottomGapToScreen(insets: SafeAreaInsets): number {
  if (insets.top <= 0) return 0
  const screenHeight = Math.max(window.screen.height, window.screen.width)
  return Math.max(0, screenHeight - window.innerHeight)
}

export function collectViewportMetrics(): ViewportMetrics {
  const insets = readSafeAreaInsets()
  const rectBottom = (selector: string) => {
    const el = document.querySelector(selector)
    return el ? Math.round(el.getBoundingClientRect().bottom) : null
  }
  return {
    buildId: __BUILD_ID__,
    standalone: isStandalone(),
    displayModeMatches: Boolean(window.matchMedia?.('(display-mode: standalone)').matches),
    navigatorStandalone:
      (window.navigator as Navigator & { standalone?: boolean }).standalone ?? null,
    insets,
    innerHeight: window.innerHeight,
    clientHeight: document.documentElement.clientHeight,
    screenHeight: window.screen.height,
    visualViewportHeight: window.visualViewport ? Math.round(window.visualViewport.height) : null,
    bottomGap: bottomGapToScreen(insets),
    viewportMeta:
      document.querySelector<HTMLMetaElement>('meta[name="viewport"]')?.content.trim() ?? '(缺失)',
    statusBarStyle:
      document
        .querySelector<HTMLMetaElement>('meta[name="apple-mobile-web-app-status-bar-style"]')
        ?.content.trim() ?? '(缺失)',
    appHostBottom: rectBottom('.app-host'),
    tabBarBottom: rectBottom('.tabbar-shell'),
  }
}

export function installStandaloneFlag() {
  if (typeof window === 'undefined' || typeof document === 'undefined') return

  const root = document.documentElement
  const standalone = isStandalone()
  root.classList.toggle('is-standalone', standalone)
  if (!standalone) return

  ensureCoverViewport()

  // 万一系统仍然没把屏幕底部给到布局视口（例如主屏图标是改状态栏样式之前添加的），
  // 退而求其次：让那条画不到的区域看起来是底栏的一部分。
  // 首帧 innerHeight 可能还没定，下一帧再确认一次。
  const syncBottomReach = () => {
    root.classList.toggle('no-bottom-reach', bottomGapToScreen(readSafeAreaInsets()) > 0)
  }
  syncBottomReach()
  requestAnimationFrame(syncBottomReach)
  window.addEventListener('orientationchange', () => window.setTimeout(syncBottomReach, 250))
}
