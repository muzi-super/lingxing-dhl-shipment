<script setup lang="ts">
// useRoute：获取当前路由信息（用于高亮当前激活的菜单项）
import {useRoute} from 'vue-router'
// 递归渲染菜单项的子组件
import MenuTreeItem from '@/components/system_components/menu/MenuTreeItem.vue'
import {useMenus} from '@/utils/menu'

const route = useRoute()

// 响应式共享菜单数据（router/index.ts 的 setupRoutes 拉取后这里自动更新），不再独立请求
const menusData = useMenus()
</script>

<template>
  <!-- el-scrollbar：菜单过多时提供纵向滚动 -->
  <el-scrollbar>
    <el-menu router :default-active="route.path">
      <MenuTreeItem :menus="menusData"/>
    </el-menu>
  </el-scrollbar>
</template>

<style scoped>
</style>