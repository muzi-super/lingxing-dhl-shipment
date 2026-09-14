/**
 * TypeScript 默认不认识 .vue 文件的导入（如 import App from './App.vue'），
 * 这里通过模块声明告诉 TS：所有 .vue 文件导入后都是一个 Vue 组件，
 * 从而消除 IDE / vue-tsc 的类型报错。
 */
declare module '*.vue' {
    import type {DefineComponent} from 'vue'
    const component: DefineComponent<{}, {}, any>
    export default component
}
