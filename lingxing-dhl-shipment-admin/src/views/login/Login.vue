<script setup lang="ts">
import {reactive, ref} from 'vue'
import {useRoute, useRouter} from 'vue-router'
import {ElMessage, type FormInstance, type FormRules} from 'element-plus'
import {Lock, User} from '@element-plus/icons-vue'
import request from '@/utils/request'
import {setTokens} from '@/utils/token'
import {setPerms} from '@/utils/permission'
import {setupRoutes} from '@/router'

const router = useRouter()
const route = useRoute()

const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({username: '', password: ''})

const rules: FormRules = {
  username: [{required: true, message: '请输入用户名', trigger: 'blur'}],
  password: [{required: true, message: '请输入密码', trigger: 'blur'}],
}

const handleLogin = async () => {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    // 密码明文传输（靠 TLS 保护），前端不做预哈希，见设计文档 §14.1
    const res: any = await request.post('/auth/login', {
      username: form.username,
      password: form.password,
    })
    setTokens(res.access_token, res.refresh_token, form.username)
    setPerms(res.perms ?? [])
    // 关键顺序：先拉菜单注册动态路由，再跳转，否则目标页面是 404
    const firstPath = await setupRoutes()
    ElMessage.success('登录成功')
    await router.replace((route.query.redirect as string) || firstPath || '/')
  } catch (e: any) {
    ElMessage.error(e === 'invalid credentials' ? '用户名或密码错误' : (typeof e === 'string' ? e : '登录失败'))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login_page">
    <el-card class="login_card">
      <h2 class="login_title">多平台订单履约系统</h2>
      <el-form ref="formRef" :model="form" :rules="rules" size="large" @keyup.enter="handleLogin">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" :prefix-icon="User" clearable/>
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="form.password" placeholder="密码" :prefix-icon="Lock" type="password" show-password/>
        </el-form-item>
        <el-form-item>
          <el-button class="login_button" type="primary" :loading="loading" @click="handleLogin">登 录</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>.login_page {
  width: 100%;
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1c63b9 0%, #66a6ff 100%);
}

.login_card {
  width: 380px;
  border-radius: 10px;
}

.login_title {
  margin: 0 0 24px;
  text-align: center;
  font-size: 20px;
}

.login_button {
  width: 100%;
}
</style>