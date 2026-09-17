import {createRouter, createWebHashHistory, type RouteRecordRaw} from 'vue-router'
import NotFound from '@/views/error/404.vue'
import Login from '@/views/login/Login.vue'
import {isLoggedIn} from '@/utils/token'
import {loadMenus, clearMenus} from '@/utils/menu'
import {ElMessage} from "element-plus";

// 屏蔽 vue-router 在「动态 addRoute 场景」下的无害警告：
// 守卫 await setupRoutes() 完成前会初次匹配一次，路由表里没业务路由就 warn；
// 守卫 addRoute 完成后会 return {...to, replace:true} 重进，命中刚注册的路由。
// 这条 warn 是已知无害的，生产环境无影响（仅开发期控制台噪音）。
if (import.meta.env.DEV) {
    const _warn = console.warn
    console.warn = (...args: any[]) => {
        const msg = typeof args[0] === 'string' ? args[0] : ''
        if (msg.includes('No match found for location with path')) return
        _warn(...args)
    }
}

const modules = import.meta.glob('/src/views/**/*.vue')

const resolve = (comp?: string) => {
    if (!comp) return undefined
    return modules[`/src/views/${comp}.vue`] ?? NotFound
}

function flatten(nodes: any[], parentPath = ''): any[] {
    const routes: any[] = []
    for (const n of nodes) {
        const full = n.path.startsWith('/') ? n.path : `${parentPath}/${n.path}`
        routes.push({
            path: full,
            name: n.name,
            redirect: n.redirect || undefined,
            component: resolve(n.component),
            meta: n.meta ?? {},
        })
        if (n.children?.length) {
            routes.push(...flatten(n.children, full))
        }
    }
    return routes
}

// 静态路由
const routes: RouteRecordRaw[] = [
    {path: '/login', name: 'Login', component: Login},
    {path: '/', name: 'Root', component: NotFound},
]

export const router = createRouter({
    history: createWebHashHistory(),
    routes,
})

let routesLoaded = false
let firstPath = ''
// ★ 新增：path → title 平表，供面包屑/标题反查（数据全部来自已注册路由）
const titleMap = new Map<string, string>()

export async function setupRoutes(): Promise<string> {
    if (routesLoaded) return firstPath
    const menus = await loadMenus()

    for (const r of flatten(menus)) {
        if (r.meta?.title) titleMap.set(r.path, r.meta.title)
        if (!r.component) continue
        if (!firstPath) firstPath = r.path
        if (!router.hasRoute(r.name)) router.addRoute(r)
    }
    router.addRoute({path: '/:pathMatch(.*)*', name: 'NotFound', component: NotFound})

    routesLoaded = true
    return firstPath || '/'
}

// ★ 新增：导出给 TitleTool 用，拿 path→title 平表
export function getTitleMap(): Map<string, string> {
    return titleMap
}

export function resetRoutes() {
    routesLoaded = false
    firstPath = ''
    titleMap.clear()   // 登出清空，下次登录重建
    clearMenus()       // 同步清空菜单缓存，下次登录重新拉取
}

router.beforeEach(async (to) => {
    if (to.path === '/login') return isLoggedIn() ? '/' : true
    if (!isLoggedIn()) return {path: '/login', query: {redirect: to.fullPath}}

    // 已登录但业务路由还没注册：先拉菜单注册，再重进当前地址命中刚注册的路由
    if (!routesLoaded) {
        try {
            await setupRoutes()
        } catch (e: any) {
            // 菜单加载失败（典型：401 token 过期；网络异常）
            // 不兜底就会白屏：路由没注册、当前导航失败
            // 清掉失效 token，避免死循环
            localStorage.removeItem('access_token')
            ElMessage.error(typeof e === 'string' ? e : '登录失效，请重新登录')
            return {path: '/login', query: {redirect: to.fullPath}}
        }
        // 关键：当前这次导航是在 addRoute 之前判定的"未匹配"流程，
        // 必须重进一次，才能命中刚注册的路由
        return {...to, replace: true}
    }
    if (to.path === '/') return {path: firstPath, replace: true}
    return true
})
