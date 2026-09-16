<script setup lang="ts">
import {ref, reactive, computed, onMounted} from 'vue'
import {ElMessage} from 'element-plus'
import {Plus} from '@element-plus/icons-vue'
import request from '@/utils/request'
import {getUsername} from '@/utils/token'
import {hasPerm} from '@/utils/permission'

interface UserROW {
  id: number
  username: string
  passwd: string
  permission_keys: string[]
  created_at: string
  updated_at: string
}


// ==================== 状态（数据） ====================
// 列表
const tableData = ref<UserROW[]>([])
const loading = ref(false)

// 筛选
const filters = reactive({
  username: '',
})

// 分页
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 勾选
const selectedRows = ref<UserROW[]>([])
const selectedIds = ref<number[]>([])

// 权限全集（来自 /system/permission/list）
const allPermKeys = ref<string[]>([])

// 当前登录用户（禁止对自己做删除/编辑）
const currentUsername = getUsername()

// 用户表单弹窗（编辑 / 新建共用）
const dialogVisible = ref(false)
const dialogType = ref<'edit' | 'add'>('add')
const form = reactive({
  id: 0,
  username: '',
  passwd: '',
  permission_keys: [] as string[],
})


// ==================== 计算属性 ====================
// 弹窗标题
const dialogTitle = computed(() => (dialogType.value === 'edit' ? '编辑用户' : '新建用户'))

// 弹窗内可添加的权限（全集 - 已选）
const addablePerms = computed(() =>
    allPermKeys.value.filter(k => !form.permission_keys.includes(k)))

// 当前登录用户不允许被勾选（避免误删/误改自己）
const selectable = (row: UserROW) => row.username !== currentUsername


// ==================== 列表查询 ====================
const fetchUsers = async () => {
  loading.value = true
  try {
    const res: any = await request.post('/system/user/list', {
      page_no: currentPage.value,
      page_size: pageSize.value,
      username: filters.username || undefined,
    })
    tableData.value = res?.data ?? []
    total.value = res?.total ?? 0
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '加载用户列表失败')
  } finally {
    loading.value = false
  }
}

const fetchPermissions = async () => {
  try {
    const res: any = await request.get('/system/permission/list')
    allPermKeys.value = res?.data ?? []
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '加载权限列表失败')
  }
}


// ==================== 筛选 / 分页事件 ====================
const handleSearch = () => {
  currentPage.value = 1
  fetchUsers()
}

const handleReset = () => {
  filters.username = ''
  currentPage.value = 1
  fetchUsers()
}

const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  fetchUsers()
}

const handleCurrentChange = (page: number) => {
  currentPage.value = page
  fetchUsers()
}


// ==================== 勾选事件 ====================
const handleSelectionChange = (rows: UserROW[]) => {
  selectedRows.value = rows
  selectedIds.value = rows.map(r => r.id)
}


// ==================== 删除 ====================
const handleDelete = async (target: UserROW | number[]) => {
  const ids = Array.isArray(target) ? target : [target.id]
  if (!ids.length) return
  try {
    const res: any = await request.post(`/system/user/delete`, {ids: ids})
    ElMessage.success(res?.message || '删除成功')
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '删除用户失败')
  } finally {
    await fetchUsers()
  }
}


// ==================== 用户表单弹窗（编辑 / 新建共用） ====================
// 打开编辑弹窗
const handleEdit = (row: UserROW) => {
  dialogType.value = 'edit'
  form.id = row.id
  form.username = row.username
  form.passwd = ''
  form.permission_keys = [...row.permission_keys]   // 拷贝，避免直接改动表格行数据
  dialogVisible.value = true
}

// 打开新建弹窗
const handleAdd = () => {
  dialogType.value = 'add'
  form.id = 0
  form.username = ''
  form.passwd = ''
  form.permission_keys = []
  dialogVisible.value = true
}

// 权限增删（弹窗内操作 form.permission_keys）
const addPerm = (key: string) => {
  if (!form.permission_keys.includes(key)) form.permission_keys.push(key)
}

const removePerm = (key: string) => {
  form.permission_keys = form.permission_keys.filter(k => k !== key)
}

// 提交：按 dialogType 分流到 update / add
const submit = async () => {
  const isEdit = dialogType.value === 'edit'

  if (!isEdit) {
    if (!form.username.trim()) {
      ElMessage.warning('请输入用户名')
      return
    }
    if (!form.passwd) {
      ElMessage.warning('请输入密码')
      return
    }
  }

  const payload: any = isEdit
      ? {user_id: form.id, passwd: form.passwd, permission_keys: form.permission_keys}
      : {username: form.username.trim(), passwd: form.passwd, permission_keys: form.permission_keys}

  const url = isEdit ? '/system/user/update' : '/system/user/add'
  const successMsg = isEdit ? '更新成功' : '用户添加成功'

  try {
    const res: any = await request.post(url, payload)
    ElMessage.success(res?.message || successMsg)
    dialogVisible.value = false
    await fetchUsers()
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : (isEdit ? '更新失败' : '添加用户失败'))
  }
}


// ==================== 初始化 ====================
onMounted(fetchUsers)
onMounted(fetchPermissions)
</script>


<template>
  <div class="user_page">
    <!-- 工具栏：筛选 + 批量操作 -->
    <div class="user_toolbar">
      <div class="toolbar_row">
        <el-input
            v-model="filters.username"
            placeholder="用户名称"
            clearable style="width: 220px"
            @keyup.enter="handleSearch"
        />
        <el-button type="primary" @click="handleSearch">查询</el-button>
        <el-button type="danger" @click="handleReset">重置</el-button>
      </div>
      <div class="toolbar_row">
        <el-button v-if="hasPerm('system:user:add')" type="primary" @click="handleAdd">新建用户</el-button>
        <el-button v-if="hasPerm('system:user:delete')"
                   type="danger"
                   @click="handleDelete(selectedIds)"
                   :disabled="selectedIds.length === 0">批量删除
        </el-button>
      </div>
    </div>

    <!-- 表格 -->
    <div class="user_table_wrap">
      <el-table
          :data="tableData"
          v-loading="loading"
          height="100%"
          row-key="id"
          @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" :selectable="selectable" width="55"/>
        <el-table-column prop="username" label="用户名" min-width="180"/>
        <el-table-column prop="passwd" label="密码" min-width="180"/>
        <el-table-column label="权限列表" min-width="170">
          <template #default="{row}">
            <template v-if="row.permission_keys?.length">
              <el-tag v-for="key in row.permission_keys" :key="key" size="small" style="margin-right: 4px">
                {{ key }}
              </el-tag>
            </template>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" min-width="170"/>
        <el-table-column prop="updated_at" label="更新时间" min-width="170"/>

        <el-table-column align="center" fixed="right" label="操作" width="140">
          <template #default="{row}">
            <div class="operation_button">
              <el-button type="primary"
                         v-if="hasPerm('system:user:update')"
                         :disabled="row.username === currentUsername"
                         @click="handleEdit(row)"
              >编辑
              </el-button>
              <el-button type="danger"
                         v-if="hasPerm('system:user:delete')"
                         :disabled="row.username === currentUsername"
                         @click="handleDelete(row)"
              >删除
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 分页 -->
    <div class="user_pagination">
      <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
      />
    </div>
  </div>

  <!-- 用户表单弹窗（编辑 / 新建共用） -->
  <el-dialog v-model="dialogVisible" :title="dialogTitle" width="480px">
    <el-form label-width="80px">
      <el-form-item label="用户名">
        <el-input
            v-model="form.username"
            :disabled="dialogType === 'edit'"
            :placeholder="dialogType === 'edit' ? '' : '请输入用户名'"/>
      </el-form-item>
      <el-form-item label="密码">
        <el-input
            v-model="form.passwd"
            type="password"
            show-password
            :placeholder="dialogType === 'edit' ? '留空则不修改' : '请输入密码'"/>
      </el-form-item>
      <el-form-item label="权限列表">
        <div style="display:flex; flex-wrap:wrap; align-items:center; gap:4px">
          <el-tag v-for="key in form.permission_keys" :key="key" size="small" closable
                  @close="removePerm(key)">
            {{ key }}
          </el-tag>
          <el-popover placement="bottom" :width="280" trigger="click">
            <template #reference>
              <el-button size="small" type="primary" plain :icon="Plus" circle/>
            </template>
            <div v-if="addablePerms.length" style="display:flex; flex-wrap:wrap; gap:6px">
              <el-tag v-for="k in addablePerms" :key="k" size="small"
                      style="cursor:pointer" @click="addPerm(k)">
                {{ k }}
              </el-tag>
            </div>
            <el-empty v-else description="没有可添加的权限" :image-size="60"/>
          </el-popover>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" @click="submit">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.user_page {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.user_toolbar {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
  padding: 8px;
}

.toolbar_row {
  display: flex;
  justify-content: flex-start;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}


.user_table_wrap {
  flex: 1;
  min-height: 0;
}

.operation_button {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 6px;
}

.operation_button .el-button + .el-button {
  margin-left: 0;
}

.user_pagination {
  flex-shrink: 0;
  display: flex;
  justify-content: flex-end;
  padding: 8px;
}
</style>