<script setup lang="ts">
/**
 * 递归菜单项组件：
 * - menus：当前层级要渲染的菜单数组
 * - basePath：父级累计路径，用于把子菜单的相对路径拼成完整路径
 *
 * 递归原理：<script setup> 组件可以在自己的模板里通过文件名（MenuTreeItem）
 * 自引用，因此无需 import 自己。注意千万不能显式 import 自己，会死循环白屏。
 */
const props = defineProps<{ menus: any[], basePath?: string }>()
/**
 * 计算完整路径：
 * - 绝对路径（以 / 开头）原样返回
 * - 相对路径拼上父级路径，如 'orders' + '/shipment' → '/shipment/orders'
 * 这个完整路径会作为菜单项的 index，el-menu 的 router 模式按它跳转
 */
const fullPath = (path: string) =>
    path.startsWith('/') ? path : `${props.basePath ?? ''}/${path}`

/**
 * 判断是否只有一个子菜单
 * // 只有一个可见子菜单的目录节点，不展示折叠壳，直接显示它的子菜单
 */
// const hasSingleChild = (m: any) => m.children?.length === 1
</script>

<template>
  <template v-for="m in menus" :key="m.id">
    <!-- 只有一个子菜单：跳过本层外壳，直接渲染唯一子项（路径通过 base-path 继续累计） -->
<!--    <MenuTreeItem v-if="hasSingleChild(m)" :menus="m.children" :base-path="fullPath(m.path)"/>-->
    <!-- 有多个子菜单：渲染成可折叠的子菜单，并递归渲染 children -->
    <el-sub-menu v-if="m.children?.length" :index="fullPath(m.path)">
<!--    <el-sub-menu v-else-if="m.children?.length" :index="fullPath(m.path)"> 只有一个子菜单生效时，需要使用这个-->
      <template #title>{{ m.meta?.title }}</template>
      <MenuTreeItem :menus="m.children" :base-path="fullPath(m.path)"/>
    </el-sub-menu>
    <!-- 无子菜单：渲染成可点击的叶子菜单项 -->
    <el-menu-item v-else :index="fullPath(m.path)">
      {{ m.meta?.title }}
    </el-menu-item>
  </template>
</template>

<style scoped>

</style>
