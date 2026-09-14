const PERMS_KEY = 'perms'

// 登录后写入用户权限 key 列表（来自后端 /auth/login 响应的 perms）
export const setPerms = (perms: string[]) =>
    localStorage.setItem(PERMS_KEY, JSON.stringify(perms ?? []))

// 读取权限列表
export const getPerms = (): string[] => {
    try {
        return JSON.parse(localStorage.getItem(PERMS_KEY) ?? '[]')
    } catch {
        return []
    }
}

// 判断是否有某个权限（按钮级显隐用）
export const hasPerm = (key: string): boolean => getPerms().includes(key)

// 登出时清空
export const clearPerms = () => localStorage.removeItem(PERMS_KEY)
