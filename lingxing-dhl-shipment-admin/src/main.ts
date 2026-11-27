import {createApp} from 'vue'
import ElementPlus from 'element-plus'
// Element Plus 简体中文语言包
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'   // Element Plus 全量样式
import './style.css'                   // 全局基础样式（Vite 脚手架默认样式）
import App from './App.vue'            // 根组件
import {router} from '@/router'        // 路由实例（'@' 是 src 目录的别名，见 vite.config.ts）

// 创建 Vue 应用实例
const app = createApp(App)
// 注册路由：注册后全局可用 <router-view/>、useRoute()、useRouter()
app.use(router)
// 全量注册 Element Plus：注册后模板中可直接使用 el-button、el-table 等组件,,指定语言包为简体中文
app.use(ElementPlus, {locale: zhCn})
// 挂载到 index.html 中的 #app 节点
app.mount('#app')
