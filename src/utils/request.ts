import axios from 'axios'
import {ElMessage} from 'element-plus'
import {clearTokens, getAccessToken, getRefreshToken, setTokens} from '@/utils/token'

const request = axios.create({
    baseURL: "/api/v1",
    timeout: 15000,
})

// 请求拦截：自动带 JWT（后端 get_claims 做 HS256 验签并据此识别操作人）
request.interceptors.request.use((config: any) => {
    const token = getAccessToken()
    if (token) config.headers.Authorization = `Bearer ${token}`
    return config
})

// ===== 401 验签失败：用 refresh_token 换新 access_token 后重发原请求 =====
// 并发多个请求同时 401 时共享同一个 refresh promise，避免重复换签
let refreshing: Promise<string> | null = null

// 用裸 axios 调 refresh，避免再进本实例的 401 拦截形成死循环
const doRefresh = async (): Promise<string> => {
    const refreshToken = getRefreshToken()
    if (!refreshToken) throw new Error('no refresh token')
    const res = await axios.post('/api/v1/auth/refresh', {refresh_token: refreshToken})
    setTokens(res.data.access_token, res.data.refresh_token)
    return res.data.access_token
}

// 换签也失败：清空令牌踢回登录页（hash 路由），并记住原目标地址
// ★ 这里是全项目唯一确定「验签彻底失败」的点，统一在此弹一次登录失效提示
let loginExpiredNotified = false
const gotoLogin = () => {
    if (!loginExpiredNotified) {
        loginExpiredNotified = true
        ElMessage.error('登录失效，请重新登录')
        // 3 秒后复位，允许下次失效再次提示（避免同一次踢回期间重复弹）
        setTimeout(() => (loginExpiredNotified = false), 3000)
    }
    clearTokens()
    const current = window.location.hash.slice(1) || '/'
    window.location.hash = `#/login?redirect=${encodeURIComponent(current)}`
}

// 响应拦截：统一解包 + 错误处理（401 → 换签重试一次）
request.interceptors.response.use(
    (res: any) => {
        // blob 下载请求：返回完整响应对象（含 headers），否则拿不到 Content-Disposition 里的文件名
        if (res.config?.responseType === 'blob') {
            return res
        }
        return res.data                       // 普通 JSON 请求照旧，直接返回后端 data 字段
    },
    async (err: any) => {
        const config: any = err.config ?? {}
        const status = err.response?.status
        const url: string = config.url ?? ''
        const isAuthApi = url.includes('/auth/login') || url.includes('/auth/refresh')

        // 验签失败（access 过期）：换签一次并重发原请求；登录/刷新接口本身除外
        if (status === 401 && !isAuthApi && !config._retry) {
            config._retry = true
            try {
                refreshing = refreshing ?? doRefresh().finally(() => (refreshing = null))
                const token = await refreshing
                config.headers.Authorization = `Bearer ${token}`
                return request(config)
            } catch {
                gotoLogin()
                return Promise.reject(err)   // 换签失败：立即终止，避免进入下方分支重复处理
            }
        }

        // 登录/刷新接口自身 401，或换签重试后仍 401：清令牌踢回登录，不再二次换签
        if (status === 401) {
            clearTokens()
            if (isAuthApi || config._retry) {
                gotoLogin()
                return Promise.reject(err)
            }
        }

        // 统一解出后端错误信息：blob 响应下 err.response.data 是 Blob（内容为 JSON 字符串），
        // 直接 .detail 取不到，需要先读文本再 JSON.parse
        const data = err.response?.data
        if (data instanceof Blob && data.type.includes('application/json')) {
            try {
                const parsed = JSON.parse(await data.text())
                return Promise.reject(parsed?.detail || parsed?.message || err.message)
            } catch {
                return Promise.reject(err.message)
            }
        }
        return Promise.reject(data?.detail || err.message)
    }
)

export default request