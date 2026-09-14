import request from '@/utils/request'

/**
 * 统一的文件下载工具。
 *
 * 后端所有下载接口都返回「文件字节流」（PDF / ZIP / 图片等），
 * 仅在失败时返回 JSON（application/json，含 detail/message）。
 *
 * 分层：
 *   - fetchBlob       拿原始响应（含 headers，可解析后端文件名）
 *   - triggerDownload 触发浏览器下载（统一处理 blob URL 生命周期）
 *   - downloadFile    组合「拿 blob → 判错 → 下载」，覆盖绝大多数下载场景
 */

/** 从 Content-Disposition 响应头解析文件名，解析失败回退 fallback */
export function parseFilename(disposition: string | undefined, fallback: string): string {
  if (!disposition) return fallback
  // 兼容 filename=xxx.zip / filename="xxx.zip" / filename*=UTF-8''xxx.zip
  const star = disposition.match(/filename\*=(?:UTF-8'')?([^;]+)/i)
  if (star) {
    try {
      return decodeURIComponent(star[1].replace(/"/g, ''))
    } catch {
      /* ignore */
    }
  }
  const m = disposition.match(/filename="?([^";]+)"?/i)
  return m ? m[1] : fallback
}

/**
 * 以 blob 请求后端接口，返回原始响应对象（含 data 与 headers）。
 * 由于 request 拦截器对 blob 响应返回完整 res，这里 res.data 是 Blob，res.headers 是响应头。
 */
async function fetchBlob(method: 'get' | 'post', url: string, data: any = null): Promise<any> {
  const config = {responseType: 'blob' as const}
  return method === 'get'
      ? await request.get(url, config)
      : await request.post(url, data, config)
}

/** 从响应对象里取 Blob（兼容直接传 Blob 的情况） */
function toBlob(res: any): Blob {
  return res instanceof Blob ? res : res.data
}

/** 从 blob 里尝试解析后端 JSON（错误信息），非 JSON 返回 null */
export async function parseJsonError(blob: Blob): Promise<any | null> {
  // 只有后端明确返回 application/json 才可能是错误；其他类型直接跳过
  if (!blob.type.includes('application/json')) return null
  try {
    return JSON.parse(await blob.text())
  } catch {
    return null
  }
}

/** 触发浏览器下载（内部处理 blob URL 生命周期） */
export function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  // 延迟释放：a.click() 的下载启动是异步的，立即 revoke 会取消下载
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/**
 * 下载文件（核心入口，覆盖单条/批量下载的通用场景）。
 * 文件名优先用后端 Content-Disposition，缺失时回退传入的 fallback。
 * @param method  请求方法，'get' | 'post'
 * @param url     请求地址（相对 baseURL）
 * @param data    请求体（get 忽略；post 可传对象或 null）
 * @param filename 下载文件名（后端未传时的兜底名）
 * @param errTip  失败时兜底提示文案
 * @returns 下载成功返回 true；后端报错时抛错（由调用方 catch 提示）
 */
export async function downloadFile(
    method: 'get' | 'post',
    url: string,
    data: any = null,
    filename: string,
    errTip: string,
): Promise<boolean> {
  const res = await fetchBlob(method, url, data)
  const blob = toBlob(res)
  const errJson = await parseJsonError(blob)
  if (errJson) {
    throw new Error(errJson?.detail || errJson?.message || errJson?.error || errTip)
  }
  const finalName = parseFilename(res.headers?.['content-disposition'], filename)
  triggerDownload(blob, finalName)
  return true
}

/**
 * 供「批量下载需区分 JSON 结果弹窗」的场景使用：
 * 返回 { blob, filename }，调用方自行判断是文件流还是 JSON。
 */
export async function fetchBlobForBatch(method: 'get' | 'post', url: string, data: any = null, fallback: string) {
  const res = await fetchBlob(method, url, data)
  const blob = toBlob(res)
  return {
    blob,
    filename: parseFilename(res.headers?.['content-disposition'], fallback),
  }
}
