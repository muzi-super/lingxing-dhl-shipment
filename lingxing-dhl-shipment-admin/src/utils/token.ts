const ACCESS_KEY = 'access_token'
const REFRESH_KEY = 'refresh_token'
const USERNAME_KEY = 'username'

export const getAccessToken = () => localStorage.getItem(ACCESS_KEY) ?? ''
export const getRefreshToken = () => localStorage.getItem(REFRESH_KEY) ?? ''
export const getUsername = () => localStorage.getItem(USERNAME_KEY) ?? ''

export const setTokens = (access: string, refresh: string, username?: string) => {
    localStorage.setItem(ACCESS_KEY, access)
    localStorage.setItem(REFRESH_KEY, refresh)
    if (username) localStorage.setItem(USERNAME_KEY, username)
}

export const clearTokens = () => {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
    localStorage.removeItem(USERNAME_KEY)
    localStorage.removeItem('perms')
    localStorage.removeItem('token')  // 清理旧版 key
}

export const isLoggedIn = () => !!getAccessToken()