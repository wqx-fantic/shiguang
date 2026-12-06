/**
 * 类 App 交互增强：让网页在浏览器中打开时操作接近原生 App。
 *
 * 职责：
 * - 禁用右键菜单（桌面）与长按系统菜单（移动端，配合 CSS -webkit-touch-callout）
 * - 禁止拖拽图片（避免浏览器默认的图片拖拽/另存为）
 * - 阻止 iOS Safari 页面级捏合缩放手势（页面缩放由 viewport meta 控制）
 *
 * 注意：不拦截输入框/富文本内的选中与复制（CSS 已对它们恢复 user-select）。
 */
export function enableNativeAppBehavior() {
  if (typeof document === 'undefined') return

  // 1. 图片拖拽（不再全局拦截 contextmenu，长按菜单留给系统或页面自己的指令）
  document.addEventListener('dragstart', (e) => {
    const target = e.target as HTMLElement | null
    if (target && target.closest('img, picture, video')) e.preventDefault()
  })

  // 3. iOS Safari 手势事件兜底：阻止页面级捏合缩放
  document.addEventListener('gesturestart', (e) => e.preventDefault())
  document.addEventListener('gesturechange', (e) => e.preventDefault())
}
