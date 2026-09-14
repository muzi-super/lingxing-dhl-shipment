<script setup lang="ts">
import {computed} from 'vue'
import {useRoute} from 'vue-router'
// 左侧菜单栏组件
import MenuTree from "@/components/system_components/menu/MenuTree.vue"
// 顶部标题栏组件
import TitleTool from "@/components/system_components/title/TitleTool.vue"

const route = useRoute()
// 登录页独立全屏展示，不套侧边栏/顶栏布局
const isLogin = computed(() => route.path === '/login')
</script>

<!--


  整体采用 Element Plus 的 Container 布局：
  ┌────────────────────────────────────────┐
  │ el-aside(菜单) │ el-header(标题栏)      │
  │               ├────────────────────────┤
  │               │ el-main(路由页面出口)   │
  └────────────────────────────────────────┘
-->
<template>
  <router-view v-if="isLogin"/>
  <div v-else class="common-layout">
    <el-container class="layout_container">
      <!-- 左侧边栏：放置导航菜单 -->
      <el-aside class="layout_aside">
        <MenuTree/>
      </el-aside>

      <el-container class="layout_right">
        <!-- 顶部标题栏 -->
        <el-header class="layout_header">
          <TitleTool/>
        </el-header>
        <!-- 主内容区：<router-view/> 是路由出口，
             根据当前 URL（如 #/shipment/orders）渲染 router/index.ts 中匹配到的页面组件 -->
        <el-main class="layout_main">
          <router-view/>
        </el-main>

      </el-container>
    </el-container>
  </div>
</template>

<style scoped>
/* 最外层容器：只负责占满一屏，不承担间距职责 */
.common-layout {
  width: 100%;
  height: 100vh;
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

/* 整体布局容器：
   - width: 100% 必须保留，否则侧边栏 12% 没有参照、整体也撑不满
   - padding + box-sizing: border-box：四周 3px 留白算在 100% 高度之内，不会撑出垂直滚动条
   - gap：侧边栏与右侧区块之间的 3px 间距 */
.layout_container {
  width: 100%;
  height: 100%;
  box-sizing: border-box;
  padding: 6px;
  gap: 6px 6px;
}

/* 右侧整体容器：控制标题栏与主内容区之间的 3px 间距 */
.layout_right {
  gap: 3px;
}

/* 左侧边栏：占整体宽度的 12% */
.layout_aside {
  text-align: center;
  border-radius: 8px;
  box-shadow: 0 1px 12px 0 rgba(181, 178, 178, 0.6);
  width: 12%;
  flex-shrink: 0;
  overflow: hidden;
}

/* 顶部标题栏：左右两端对齐（左侧面包屑、右侧用户信息） */
.layout_header {
  display: flex;
  border-radius: 6px;
  box-shadow: 0 1px 12px 0 rgba(181, 178, 178, 0.6);
  background: rgba(0, 166, 255, 0.44);
  color: #000000;
  text-align: right;
  height: 5%;
  justify-content: space-between;
  align-items: center;
  overflow: hidden;
}

/* 主内容区去掉默认内边距，让表格等组件贴边显示 */
.layout_main {
  border-radius: 8px;
  box-shadow: 0 1px 12px 0 rgba(181, 178, 178, 0.6);
  padding: 0;
  overflow: hidden;
}
</style>
