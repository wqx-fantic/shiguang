const MAX_DIMENSION = 1920
const TARGET_BYTES = 500 * 1024
const QUALITY_STEPS = [0.82, 0.7, 0.6, 0.5]

/**
 * 手机拍照图压缩为 WebP：长边 ≤1920、目标 ≤500KB。
 * GIF 保持原样（避免破坏动图）；压缩失败时回退原文件。
 */
export async function compressImage(file: File): Promise<File> {
  if (file.type === 'image/gif') return file
  if (!file.type.startsWith('image/')) return file

  try {
    const bitmap = await createImageBitmap(file)
    const scale = Math.min(1, MAX_DIMENSION / Math.max(bitmap.width, bitmap.height))
    const width = Math.max(1, Math.round(bitmap.width * scale))
    const height = Math.max(1, Math.round(bitmap.height * scale))

    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const ctx = canvas.getContext('2d')
    if (!ctx) return file
    ctx.drawImage(bitmap, 0, 0, width, height)
    bitmap.close()

    for (const quality of QUALITY_STEPS) {
      const blob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob(resolve, 'image/webp', quality),
      )
      if (
        blob &&
        (blob.size <= TARGET_BYTES || quality === QUALITY_STEPS[QUALITY_STEPS.length - 1])
      ) {
        const baseName = file.name.replace(/\.(jpe?g|png|webp)$/i, '')
        return new File([blob], `${baseName}.webp`, { type: 'image/webp' })
      }
    }
    return file
  } catch {
    return file
  }
}
