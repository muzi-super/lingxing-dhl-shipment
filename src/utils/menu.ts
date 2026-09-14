import request from '@/utils/request'
import {ref} from 'vue'

export interface MenuMeta {
  icon: string
  title: string
}

export interface Menu {
  id: number
  name: string
  path: string
  component?: string     // 叶子节点才有，目录没有
  redirect?: string
  meta: MenuMeta
  children?: Menu[]
}

/**
 * 菜单数据（响应式共享）：全项目唯一一份。
 * - router/index.ts 的 setupRoutes() 用它注册路由
 * - MenuTree.vue 用它渲染左侧菜单
 * - 只有 loadMenus() 会真正发 /menus/list 请求，避免重复拉取
 */
const menusData = ref<Menu[]>([])
let loading: Promise<Menu[]> | null = null

/**
 * 拉取菜单（带缓存 + 并发去重）。
 * 多个调用方同时触发时，共享同一个 in-flight promise，只会发一次请求。
 */
export async function loadMenus(): Promise<Menu[]> {
    if (menusData.value.length) return menusData.value
    if (!loading) {
        loading = request.get('/menus/list')
            .then((res: any) => {
                menusData.value = (res?.data ?? []) as Menu[]
                return menusData.value
            })
            .finally(() => {
                loading = null
            })
    }
    return loading
}

/**
 * 响应式读取菜单（不发起请求）。MenuTree 直接用，菜单加载完成后自动更新。
 */
export function useMenus() {
    return menusData
}

/**
 * 清空缓存（登出时调用，下次登录重新拉取）。
 */
export function clearMenus() {
    menusData.value = []
}
