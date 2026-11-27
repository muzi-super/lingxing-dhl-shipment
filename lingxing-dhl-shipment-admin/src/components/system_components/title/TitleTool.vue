<script setup lang="ts">
import {Setting} from '@element-plus/icons-vue'
import {useRoute, useRouter} from 'vue-router'
import {ref, watch} from 'vue'
import {clearTokens, getUsername} from '@/utils/token'
import {resetRoutes, getTitleMap} from '@/router'
import {hasPerm} from '@/utils/permission'
import Profile from '@/views/settings/Profile.vue'

const route = useRoute()
const router = useRouter()
const username = getUsername()

// 面包屑数组（来自已注册路由的 path→title 平表）
const crumbs = ref<string[]>([])

function updateCrumbs(path: string) {
  const segs = path.split('/').filter(Boolean)   // ['shipment','orders']
  let acc = ''
  crumbs.value = segs.map(s => {
    acc += '/' + s
    return getTitleMap().get(acc) ?? s          // 查不到就用原始段兜底
  })
}

// URL 一变就重算面包屑
watch(() => route.path, updateCrumbs, {immediate: true})

const hasProfilePerm = hasPerm('settings:profile:view')

const dialogVisible = ref(false)

const handleCommand = (command: string) => {
  if (command === 'logout') {
    clearTokens()
    resetRoutes()
    router.replace('/login')
  }
  if (command === 'profile') {
    dialogVisible.value = hasProfilePerm
  }
}
</script>

<template>
  <div class="header_left">
    <template v-for="(c, i) in crumbs" :key="i">
      <span style="font-size: 13px;">{{ c }}</span>
      <span v-if="i < crumbs.length - 1" style="font-size: 13px;"> > </span>
    </template>
  </div>

  <div class="header_center">
    <h2>{{ crumbs[crumbs.length - 1] }}</h2>
  </div>

  <div class="header_right">
    <el-dropdown @command="handleCommand">
      <el-icon style="margin-right: 8px;">
        <setting/>
      </el-icon>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item v-if="hasProfilePerm" command="profile">
            <span>修改密码</span>
            <Profile v-model:dialogVisible="dialogVisible"/>
          </el-dropdown-item>
          <el-dropdown-item command="logout">退出登录</el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
    <el-tag style="font-size: 15px;">{{ username || '未登录' }}</el-tag>
  </div>
</template>

<style scoped>
.header_left {
  display: flex;
  align-self: stretch;
  justify-content: flex-start;
  align-items: flex-end;
  gap: 3px;
  margin: 0;
}

.header_right {
  display: flex;
  align-self: stretch;
  justify-content: flex-end;
  align-items: center;
  gap: 3%;
}

.header_center {
  display: flex;
  align-self: stretch;
  align-items: center;
  justify-content: center;
  margin: 0;
}

.header_center h2 {
  margin: 0;
}
</style>
