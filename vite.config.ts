import vue from '@vitejs/plugin-vue'
import {defineConfig} from 'vite'
import {fileURLToPath, URL} from "node:url";

// https://vite.dev/config/
export default defineConfig({
    // 启用 Vue 单文件组件（.vue）支持
    plugins: [vue()],
    resolve: {
        alias: {
            // 路径别名：代码里写 '@/xxx' 等价于 'src/xxx'，避免深层相对路径（如 ../../../）。
            // 注意：TS 侧还需要在 tsconfig.app.json 的 paths 中同步配置，两边才能对齐。
            '@': fileURLToPath(new URL('./src', import.meta.url))
        }
    }
})
