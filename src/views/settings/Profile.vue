<script setup lang="ts">
import {ref, watch} from 'vue'
import {ElMessage} from 'element-plus'
import request from '@/utils/request'
import {clearTokens} from "@/utils/token.ts"
import {resetRoutes} from "@/router"
import {useRouter} from 'vue-router'

const router = useRouter()

const props = defineProps<{ dialogVisible: boolean }>()

const emit = defineEmits<{ (e: 'update:dialogVisible', v: boolean): void }>()

// ===== 列表数据 / 加载态 =====
const profile = ref({id: 0, username: '', passwd: '', newPasswd: ''})
const loading = ref(false)

const fetchUsers = async () => {
  loading.value = true
  try {
    const res: any = await request.get('/system/user')
    profile.value.id = res?.id ?? 0
    profile.value.username = res?.user ?? res?.username ?? ''
    profile.value.passwd = res?.passwd ?? ""
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '加载用户列表失败')
  } finally {
    loading.value = false
  }
}

const submitEdit = async () => {
  if (!profile.value.newPasswd) {
    ElMessage.warning('请输入新密码')
    return
  }
  try {
    const res: any = await request.post('/system/user/update', {
      user_id: profile.value.id,
      passwd: profile.value.newPasswd,
    })
    ElMessage.success(res?.message || '密码修改成功')
    emit('update:dialogVisible', false)
    clearTokens()
    resetRoutes()
    await router.replace('/login')
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '密码修改失败')
  }
}

watch(
    () => props.dialogVisible,
    (visible) => {
      if (visible) fetchUsers()
    }
)
</script>


<template>
  <el-dialog :model-value="props.dialogVisible"
             @update:model-value="(v: boolean) => $emit('update:dialogVisible', v)"
             title="修改密码"
             width="480px"
             append-to-body>
    <el-form label-width="80px">
      <el-form-item label="用户名">
        <el-input :model-value="profile.username" disabled/>
      </el-form-item>
      <el-form-item label="密码">
        <el-input v-model="profile.newPasswd" type="password" show-password :placeholder="profile.passwd"/>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="() => emit('update:dialogVisible', false)">取消</el-button>
      <el-button type="primary" @click="submitEdit">确定</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
</style>
