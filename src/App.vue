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
/* ===== 布局骨架 =====
 * 三个浮层块（侧边栏 / 顶栏 / 主区）共享：圆角 + 阴影 + overflow 裁剪 + 毛玻璃模糊。
 * 颜色 / 阴影 / 模糊半径统一走 :root 变量（见 src/style.css），调主题只改变量。 */

/* 最外层容器：只负责占满一屏，不承担间距职责 */
.common-layout {
  width: 100%;
  height: 100vh;      /* 100vh = 视口高度，占满一整屏 */
  margin: 0;
  padding: 0;
  box-sizing: border-box;  /* 让宽高计算含 border/padding，避免溢出 */
}

/* 整体布局容器：
   - width: 100% 必须保留，否则侧边栏 12% 没有参照、整体也撑不满
   - padding + box-sizing: border-box：四周留白算在 100% 高度内，不撑出垂直滚动条
   - gap：侧边栏与右侧区块之间的间距 */
.layout_container {
  width: 100%;
  height: 100%;
  box-sizing: border-box;
  padding: 6px;        /* 四周留白，浮层不贴屏幕边 */
  gap: 6px 6px;        /* 行间距 6px / 列间距 6px */
}

/* 右侧整体容器：控制标题栏与主内容区之间的间距 */
.layout_right {
  gap: 3px;
}

/* 三个浮层块共享的玻璃 + 圆角 + 阴影（抽公共规则，消除三处重复） */
.layout_aside,
.layout_header,
.layout_main {
  border-radius: 8px;           /* 圆角，让浮层更柔和 */
  box-shadow: var(--glass-shadow); /* 阴影：变量，浮起感 */
  overflow: hidden;             /* 裁剪内部内容，配合圆角不露角 */
  backdrop-filter: blur(var(--glass-blur)) saturate(150%);
  -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(150%);
}

/* 左侧边栏：占整体宽度的 12% */
.layout_aside {
  text-align: center;
  width: 12%;          /* 占整体宽度 12%，其余给右侧 */
  flex-shrink: 0;      /* 禁止被压缩，保持 12% 宽度 */
  /* 近白玻璃底：alpha 0.55，越小越透（透出白→白背景），越大越实 */
  background: rgba(var(--glass-bg), 0.55);
}

/* 顶部标题栏：左右两端对齐（左侧面包屑、右侧用户信息） */
.layout_header {
  display: flex;
  /* 顶栏用横向渐变（90deg 左→右），左端近白、右端更透，比侧边栏更轻 */
  background: linear-gradient(90deg,
      rgba(var(--glass-bg), 0.5),        /* 左端：近白半透明 */
      rgba(var(--glass-white), 0.35));   /* 右端：纯白更透 */
  color: #000000;
  text-align: right;
  height: 5%;          /* 顶栏高度占 5% */
  justify-content: space-between;  /* 左右两端对齐 */
  align-items: center;             /* 垂直居中 */
}

/* 主内容区去掉默认内边距，让表格等组件贴边显示 */
.layout_main {
  padding: 0;          /* 去默认 padding，表格贴边 */
  background: rgba(var(--glass-bg), 0.5);  /* 近白玻璃底，alpha 0.5 */
}
</style>
