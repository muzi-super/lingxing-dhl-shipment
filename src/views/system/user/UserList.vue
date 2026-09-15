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


// ===== 列表数据 / 加载态 =====
const tableData = ref<UserROW[]>([])
const loading = ref(false)
const editLoading = ref(false)

// ===== 筛选条件 =====
const filters = reactive({
  username: '',
})

// ===== 分页 =====
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

const fetchUsers = async () => {
  loading.value = true
  try {
    const res: any = await request.post('/system/user/list', {
      page: currentPage.value,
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

const handleDelete = async (row: UserROW) => {
  try {
    const res: any = await request.delete(`/system/user/${row.id}`)
    ElMessage.success(res?.message || '删除成功')
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '删除用户失败')
  } finally {
    await fetchUsers()
  }
}

// ===== 编辑用户 =====
const editForm = reactive({
  id: 0,
  username: '',
  password: '',
  permission: [] as string[],
})

const handleEdit = (row: UserROW) => {
  editForm.id = row.id
  editForm.username = row.username
  editForm.password = ''
  editForm.permission = [...row.permission_keys]   // 拷贝，避免直接改动表格行数据
  editLoading.value = true
}

// ===== 权限增删（弹窗内操作 editForm.permission，保存时随表单提交）=====
// 还可以添加的 = 全集 - 已选
const addablePerms = computed(() =>
    allPermKeys.value.filter(k => !editForm.permission.includes(k)))

const addPerm = (key: string) => {
  if (!editForm.permission.includes(key)) editForm.permission.push(key)
}

const removePerm = (key: string) => {
  editForm.permission = editForm.permission.filter(k => k !== key)
}

// ===== 权限全集（临时模拟数据，后续改为后端 /system/permission/list 拉取）=====
const allPermKeys = ref<string[]>([
  'system:admin',
  'system:setting',
  'system:user:add',
  'system:user:update',
  'system:user:delete',
  'order:view',
  'label:download',
])

const submitEdit = async () => {
  const payload: any = {
    user_id: editForm.id,
    passwd: editForm.password,
  }
  try {
    const res: any = await request.post('/system/user/update', payload)
    ElMessage.success(res?.message || '更新成功')
    editLoading.value = false
    await fetchUsers()
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '更新失败')
  }
}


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

// ===== 勾选 =====
const selectedRows = ref<UserROW[]>([])
const selectedIds = ref<number[]>([])

// 当前登录用户不允许被勾选（避免误删/误改自己）
const currentUsername = getUsername()
const selectable = (row: UserROW) => row.username !== currentUsername

const handleSelectionChange = (rows: UserROW[]) => {
  selectedRows.value = rows
  selectedIds.value = rows.map(r => r.id)
}

onMounted(fetchUsers)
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
        <el-button @click="handleReset">重置</el-button>
      </div>
      <div class="toolbar_row">
        <el-button v-if="hasPerm('system:user:add')" type="primary">新建用户</el-button>
        <el-button v-if="hasPerm('system:user:delete')" type="danger">批量删除</el-button>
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
          :page-sizes="[10, 20, 50, 100, 500]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
      />
    </div>
  </div>
  <el-dialog v-model="editLoading" title="编辑用户" width="480px">
    <el-form label-width="80px">
      <el-form-item label="用户名">
        <el-input :model-value="editForm.username" disabled/>
      </el-form-item>
      <el-form-item label="新密码">
        <el-input v-model="editForm.password" type="password" show-password placeholder="留空则不修改"/>
      </el-form-item>
      <el-form-item label="权限列表">
        <div style="display:flex; flex-wrap:wrap; align-items:center; gap:4px">
          <el-tag v-for="key in editForm.permission" :key="key" size="small" closable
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
      <el-button @click="editLoading = false">取消</el-button>
      <el-button type="primary" @click="submitEdit">保存</el-button>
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