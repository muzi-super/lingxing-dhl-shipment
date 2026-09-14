<script setup lang="ts">
// useRouter：获取路由实例，用于编程式跳转
import {useRouter} from 'vue-router'

const router = useRouter()
</script>

<template>
  <!-- 访问任何未在路由表中注册的地址时显示（由通配路由 /:pathMatch(.*)* 匹配） -->
  <div class="not_found">
    <h1>404</h1>
    <p>页面不存在</p>
    <!-- 点击后编程式跳转回发货管理首页 -->
    <el-button type="primary" @click="router.push('/')">返回首页</el-button>
  </div>
</template>

<style scoped>
/* 404 内容整体垂直水平居中 */
.not_found {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  gap: 10px;
}
</style>
