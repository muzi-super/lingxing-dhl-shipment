<script setup lang="ts">
import {ref, reactive, onMounted, computed} from 'vue'
import {ElMessage} from 'element-plus'
import request from '@/utils/request'
import {hasPerm} from '@/utils/permission'
import {downloadFile, fetchBlobForBatch, parseJsonError, triggerDownload} from '@/utils/download'

// ===== 类型定义（对应后端 orders 表 / OrderOut，字段为 snake_case） =====
type OrderStatus = 'S01' | 'S02' | 'S03' | 'S04' | 'S05' | 'S06' | 'S09'

interface OrderRow {
  id: number
  order_no: string
  store_name?: string | null
  platform: string
  platform_order_id?: string | null
  order_status: OrderStatus
  ship_date?: string | null
  seller_name?: string | null
  seller_street?: string | null
  seller_house?: string | null
  seller_postal?: string | null
  seller_city?: string | null
  seller_country?: string | null
  seller_contact?: string | null
  seller_email?: string | null
  receiver_name: string
  receiver_mobile?: string | null
  receiver_email?: string | null
  receiver_country_code: string
  receiver_city: string
  receiver_state_or_region?: string | null
  receiver_address_line1: string
  receiver_address_line2?: string | null
  receiver_address_line3?: string | null
  receiver_district?: string | null
  postal_code: string
  doorplate_no?: string | null
  company_name?: string | null
  address_type?: string | null
  pkg_dim_height?: number | null
  pkg_dim_length?: number | null
  pkg_dim_width?: number | null
  pkg_weight_value?: number | null
  error_message?: string | null
  created_by?: string | null
  created_at: string
  updated_by?: string | null
  updated_at: string
}

// ===== 批量接口统一返回结构 =====
// 后端所有批量处理均返回：{ code, total, success, failed, errors }
interface BatchResponse {
  code: number
  total: number
  success: number
  failed: number
  errors: any[]
}

// 结果弹窗表格里展示用的归一化行
interface BatchErrorRow {
  order_id: string
  order_no: string
  message: string
}

// ===== 平台 / 状态展示映射 =====
const platformTextMap: Record<string, string> = {
  '10025': 'OTTO',
  'platform2': '平台2',
  'platform3': '平台3',
}

const statusTextMap: Record<OrderStatus, string> = {
  S01: '新建',
  S02: '获取面单',
  S03: '已获取面单',
  S04: '获取退货单',
  S05: '已获取退货单',
  S06: '完成',
  S09: '失败',
}

const statusTagMap: Record<OrderStatus, 'info' | 'primary' | 'success' | 'warning' | 'danger'> = {
  S01: 'info',
  S02: 'primary',
  S03: 'success',
  S04: 'warning',
  S05: 'danger',
  S06: 'success',
  S09: 'danger',
}

// ===== 列表数据 / 加载态 =====
const tableData = ref<OrderRow[]>([])
const loading = ref(false)

// ===== 筛选条件 =====
const filters = reactive({
  orderNo: '',
  orderStatus: '' as OrderStatus | '',
  storeName: '',
  orderTime: '',
  platformOrderId: '',
})

// ===== 分页 =====
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

const fetchOrders = async () => {
  loading.value = true
  try {
    const res: any = await request.post('/orders/list', {
      page_no: currentPage.value,
      page_size: pageSize.value,
      order_no: filters.orderNo || undefined,
      order_status: filters.orderStatus || undefined,
      store_name: filters.storeName || undefined,
      order_time: filters.orderTime || undefined,
      platform_order_id: filters.platformOrderId || undefined
    })
    tableData.value = res?.data ?? []
    total.value = res?.total ?? 0
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '加载订单列表失败')
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  currentPage.value = 1
  fetchOrders()
}

const handleReset = () => {
  filters.orderNo = ''
  filters.orderStatus = ''
  filters.storeName = ''
  filters.orderTime = ''
  filters.platformOrderId = ''
  currentPage.value = 1
  fetchOrders()
}

const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  fetchOrders()
}

const handleCurrentChange = (page: number) => {
  currentPage.value = page
  fetchOrders()
}

// ===== 勾选 =====
const selectedRows = ref<OrderRow[]>([])
const selectedIds = ref<number[]>([])
const selectable = (row: OrderRow) => ['S01', 'S03', 'S05'].includes(row.order_status)

const handleSelectionChange = (rows: OrderRow[]) => {
  selectedRows.value = rows
  selectedIds.value = rows.map(r => r.id)
}

// ===== 按钮可用性规则（集中定义，同时驱动 disabled 和 tooltip） =====
const canShip = (row: OrderRow) => ['S01'].includes(row.order_status)
const canReturn = (row: OrderRow) => ['S01', 'S02', 'S03', 'S09'].includes(row.order_status)
const canLabel = (row: OrderRow) => ['S03', 'S04', 'S05', 'S06'].includes(row.order_status)
const canQr = (row: OrderRow) => ['S05', 'S06'].includes(row.order_status)

// 批量按钮元信息：动作名 + 允许状态文案 + 判断规则
const batchActions = {
  ship: {label: '批量发货', states: '「新建」', rule: canShip},
  return: {label: '批量退货', states: '「新建/获取面单/已获取面单/失败」', rule: canReturn},
  label: {label: '批量面单', states: '「已获取面单/获取退货单/已获取退货单/完成」', rule: canLabel},
  qr: {label: '批量退货附件', states: '「已获取退货单/完成」', rule: canQr},
} as const

type BatchActionKey = keyof typeof batchActions

// 工厂：根据规则统一生成「是否可点」和「提示文案」，避免每个按钮重复写 computed
const makeBatchState = (key: BatchActionKey) => {
  const meta = batchActions[key]
  const enabled = computed(() =>
      selectedRows.value.length > 0 && selectedRows.value.every(meta.rule)
  )
  const message = computed(() =>
      selectedRows.value.length === 0
          ? '请先勾选订单'
          : `勾选订单中存在不符合${meta.label}的状态，仅支持 ${meta.states} 状态的订单`
  )
  return {enabled, message}
}

const shipState = makeBatchState('ship')
const returnState = makeBatchState('return')
const labelState = makeBatchState('label')
const qrState = makeBatchState('qr')

// ===== 文件下载（统一走 @/utils/download，单个/批量共用同一套 blob 处理） =====

// ===== 单条操作（正确 await，loading 有效） =====
const actionLoadingD = ref<Record<number, boolean>>({})
const actionLoadingR = ref<Record<number, boolean>>({})
const downloadLoadingD = ref<Record<number, boolean>>({})
const downloadLoadingR = ref<Record<number, boolean>>({})

const shipOrder = async (row: OrderRow) => {
  actionLoadingD.value[row.id] = true
  try {
    await request.post(`/orders/${row.id}/ship`)
    ElMessage.success(`订单 ${row.order_no} 发货成功`)
    await fetchOrders()
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '发货失败')
  } finally {
    actionLoadingD.value[row.id] = false
  }
}

const returnOrder = async (row: OrderRow) => {
  actionLoadingR.value[row.id] = true
  try {
    await request.post(`/returns/${row.id}/return`)
    ElMessage.success(`订单 ${row.order_no} 退货面单已生成`)
    await fetchOrders()
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : '退货失败')
  } finally {
    actionLoadingR.value[row.id] = false
  }
}

// 单条下载统一入口：请求方法/URL/文件名/loading 不同，blob 处理逻辑已下沉到 @/utils/download
const downloadSingle = async (
    method: 'get' | 'post',
    url: string,
    filename: string,
    loadingRef: any,
    rowId: number,
    errTip: string,
) => {
  loadingRef.value[rowId] = true
  try {
    await downloadFile(method, url, null, filename, errTip)
    ElMessage.success('下载已开始')
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : (e?.message || errTip))
  } finally {
    loadingRef.value[rowId] = false
  }
}

const downloadLabel = (row: OrderRow) =>
    downloadSingle('get', `/orders/${row.id}/label`, `${row.order_no}_label.pdf`, downloadLoadingD, row.id, '下载面单失败')

const downloadQr = (row: OrderRow) =>
    downloadSingle('post', `/returns/${row.id}/download`, `${row.order_no}_return_labels.zip`, downloadLoadingR, row.id, '下载退货面单失败')

// ===== 批量操作（loading 移进函数内部，靠 await 正确关闭） =====
const batchLoadingD = ref(false)
const batchLoadingR = ref(false)
const batchLoadingL = ref(false)
const batchLoadingQ = ref(false)
const batchDialogVisible = ref(false)
const batchResult = ref<BatchResponse | null>(null)
const batchErrorRows = ref<BatchErrorRow[]>([])
const batchTitle = ref('批量操作结果')

// 从对象里按候选键名取第一个有效值，兼容后端字段命名差异
const pickField = (obj: any, keys: string[]) => {
  for (const k of keys) {
    const v = obj?.[k]
    if (v !== undefined && v !== null && v !== '') return v
  }
  return ''
}

// errors 可能是字符串数组，也可能是对象数组，统一成表格能渲染的结构
const normalizeErrors = (errors: any): BatchErrorRow[] => {
  if (!Array.isArray(errors)) return []
  return errors.map((e: any): BatchErrorRow => {
    if (typeof e === 'string') return {order_id: '', order_no: '', message: e}
    return {
      order_id: String(pickField(e, ['order_id', 'orderId', 'id'])),
      order_no: String(pickField(e, ['order_no', 'orderNo'])),
      message: String(pickField(e, ['message', 'msg', 'error', 'detail', 'reason'])),
    }
  })
}

// 统一填充结果弹窗数据：四个批量接口共用
const showBatchResult = (res: any, title: string) => {
  batchResult.value = {
    code: res?.code ?? 200,
    total: res?.total ?? 0,
    success: res?.success ?? 0,
    failed: res?.failed ?? 0,
    errors: res?.errors ?? [],
  }
  batchErrorRows.value = normalizeErrors(batchResult.value.errors)
  batchTitle.value = title
  batchDialogVisible.value = true
}

const ensureSelected = () => {
  if (selectedIds.value.length === 0) {
    ElMessage.warning('请先勾选订单')
    return false
  }
  return true
}

// 批量接口统一入参：后端只接收 { order_ids: number[] }
const batchPayload = () => ({order_ids: selectedIds.value})

// 统一封装：loading 由 loadingRef 控制，请求完成（或失败）后才关闭
const runBatch = async (url: string, tip: string, loadingRef: any) => {
  if (!ensureSelected()) return
  loadingRef.value = true
  try {
    const res: any = await request.post(url, batchPayload())
    showBatchResult(res, `${tip}结果`)
    await fetchOrders()
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : `${tip}失败`)
  } finally {
    loadingRef.value = false
  }
}

const batchShip = () => runBatch('/orders/batch-ship', '批量发货', batchLoadingD)
const batchReturn = () => runBatch('/returns/orders/batch', '批量退货', batchLoadingR)

// 批量下载：正常返回 ZIP 直接下载；若后端返回 JSON（结构与批量发货一致）则走同一个结果弹窗
const batchDownload = async (url: string, filename: string, tip: string, loadingRef: any) => {
  if (!ensureSelected()) return
  loadingRef.value = true
  try {
    const {blob, filename: finalName} = await fetchBlobForBatch('post', url, batchPayload(), filename)
    // 后端返回 JSON（批量处理结果）→ 弹窗展示；返回文件流 → 直接下载
    const json = await parseJsonError(blob)
    if (json) {
      showBatchResult(json, `${tip}结果`)
      await fetchOrders()
      return
    }
    triggerDownload(blob, finalName)
    ElMessage.success(`${tip}下载已开始`)
  } catch (e: any) {
    ElMessage.error(typeof e === 'string' ? e : `${tip}失败`)
  } finally {
    loadingRef.value = false
  }
}

const batchLabel = () => batchDownload('/orders/batch-label', 'labels.zip', '批量面单', batchLoadingL)
const batchQr = () => batchDownload('/returns/download/batch', 'qrcodes.zip', '批量退货附件', batchLoadingQ)

onMounted(fetchOrders)
</script>


<template>
  <div class="order_page">
    <!-- 工具栏：筛选 + 批量操作 -->
    <div class="order_toolbar">
      <div class="toolbar_row">
        <el-input
            v-model="filters.orderNo"
            placeholder="领星系统订单号"
            clearable style="width: 220px"
            @keyup.enter="handleSearch"
        />
        <el-input
            v-model="filters.platformOrderId"
            placeholder="平台订单号"
            clearable style="width: 220px"
            @keyup.enter="handleSearch"
        />
        <el-select v-model="filters.orderStatus" placeholder="订单状态" clearable style="width: 140px">
          <el-option label="新建" value="S01"/>
          <el-option label="获取面单" value="S02"/>
          <el-option label="已获取面单" value="S03"/>
          <el-option label="获取退货单" value="S04"/>
          <el-option label="已获取退货单" value="S05"/>
          <el-option label="完成" value="S06"/>
          <el-option label="失败" value="S09"/>
        </el-select>
        <el-input
            v-model="filters.storeName"
            placeholder="店铺名称"
            clearable style="width: 220px"
            @keyup.enter="handleSearch"
        />
        <el-date-picker
            v-model="filters.orderTime"
            type="datetime"
            placeholder="订单同步时间"
            clearable
            style="width: 220px"
            value-format="YYYY-MM-DD HH:mm:ss"
            @change="handleSearch"
        />
        <el-button type="primary" @click="handleSearch">查询</el-button>
        <el-button type="danger" @click="handleReset">重置</el-button>
      </div>

      <!--      <div class="toolbar_divider"/>-->

      <div class="toolbar_row">
        <el-tooltip :disabled="shipState.enabled.value" :content="shipState.message.value" placement="top">
          <el-button v-if="hasPerm('ship:batch')"
                     type="success"
                     :loading="batchLoadingD"
                     :disabled="!shipState.enabled.value"
                     @click="batchShip">
            批量发货
          </el-button>
        </el-tooltip>
        <el-tooltip :disabled="returnState.enabled.value" :content="returnState.message.value" placement="top">
          <el-button v-if="hasPerm('return:batch')"
                     type="warning"
                     :loading="batchLoadingR"
                     :disabled="!returnState.enabled.value"
                     @click="batchReturn">
            批量退货
          </el-button>
        </el-tooltip>
        <el-tooltip :disabled="labelState.enabled.value" :content="labelState.message.value" placement="top">
          <el-button v-if="hasPerm('label:download')"
                     type="primary"
                     :loading="batchLoadingL"
                     :disabled="!labelState.enabled.value"
                     @click="batchLabel">
            批量下载发货面单
          </el-button>
        </el-tooltip>
        <el-tooltip :disabled="qrState.enabled.value" :content="qrState.message.value" placement="top">
          <el-button v-if="hasPerm('qr:download')"
                     type="primary"
                     :loading="batchLoadingQ"
                     :disabled="!qrState.enabled.value"
                     @click="batchQr">
            批量下载退货附件
          </el-button>
        </el-tooltip>
        <span class="selected_tip">已选 {{ selectedIds.length }} 条</span>
      </div>
    </div>

    <!-- 表格 -->
    <div class="order_table_wrap">
      <el-table
          :data="tableData"
          v-loading="loading"
          height="100%"
          row-key="id"
          @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" :selectable="selectable" width="55"/>
        <el-table-column prop="order_no" label="领星系统订单号" min-width="180" fixed="left"/>
        <el-table-column prop="platform_order_id" label="平台订单号" min-width="180"/>
        <el-table-column prop="store_name" label="店铺" min-width="160"/>
        <el-table-column prop="platform" label="平台" min-width="90">
          <template #default="{ row }">
            {{ platformTextMap[row.platform] }}
          </template>
        </el-table-column>
        <el-table-column prop="order_status" label="状态" min-width="140">
          <template #default="{ row }">
            <el-tag :type="statusTagMap[row.order_status as OrderStatus]">
              {{ statusTextMap[row.order_status as OrderStatus] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="receiver_name" label="收件人" min-width="140"/>
        <el-table-column label="收货地址" min-width="280">
          <template #default="{ row }">
            {{ row.receiver_address_line1 }} {{ row.receiver_address_line2 }}
            {{ row.doorplate_no }}, {{ row.postal_code }} {{ row.receiver_city }},
            {{ row.receiver_country_code }}
          </template>
        </el-table-column>
        <el-table-column label="重量(g)" min-width="90">
          <template #default="{ row }">
            {{ row.pkg_weight_value ?? '-' }}
          </template>
        </el-table-column>

        <el-table-column prop="error_message" label="错误信息" min-width="280"/>
        <el-table-column prop="created_by" label="创建用户" min-width="170"/>
        <el-table-column prop="created_at" label="创建时间" min-width="170"/>
        <el-table-column prop="ship_date" label="发货日期" min-width="120"/>
        <el-table-column prop="updated_by" label="更新用户" min-width="170"/>
        <el-table-column prop="updated_at" label="更新时间" min-width="170"/>

        <el-table-column align="center" fixed="right" label="操作" width="140">
          <template #default="{ row }">
            <div class="operation_button">
              <el-tooltip :disabled="canShip(row)" content="仅「新建」状态的订单可发货" placement="top">
                <el-button v-if="hasPerm('ship:create')"
                           size="small"
                           type="success"
                           :loading="actionLoadingD[row.id]"
                           :disabled="!canShip(row)"
                           @click="shipOrder(row)"
                >发货
                </el-button>
              </el-tooltip>
              <el-tooltip :disabled="canReturn(row)" content="仅「新建/获取面单/已获取面单/失败」状态的订单可退货" placement="top">
                <el-button v-if="hasPerm('return:create')"
                           size="small"
                           type="warning"
                           :loading="actionLoadingR[row.id]"
                           :disabled="!canReturn(row)"
                           @click="returnOrder(row)"
                >退货
                </el-button>
              </el-tooltip>
              <el-tooltip :disabled="canLabel(row)" content="仅「已获取面单/获取退货单/已获取退货单/完成」状态的订单可下载发货面单" placement="top">
                <el-button v-if="hasPerm('label:download')"
                           type="primary"
                           size="small"
                           :disabled="!canLabel(row)"
                           @click="downloadLabel(row)">下载发货面单
                </el-button>
              </el-tooltip>
              <el-tooltip :disabled="canQr(row)" content="仅「已获取退货单/完成」状态的订单可下载退货附件" placement="top">
                <el-button v-if="hasPerm('qr:download')"
                           type="primary"
                           size="small"
                           :disabled="!canQr(row)"
                           @click="downloadQr(row)">
                  下载退货附件
                </el-button>
              </el-tooltip>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 分页 -->
    <div class="order_pagination">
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

    <!-- 批量结果弹窗：后端统一返回 { code, total, success, failed, errors } -->
    <el-dialog v-model="batchDialogVisible" :title="batchTitle" width="640px">
      <template v-if="batchResult">
        <div class="batch_summary">
          <span class="summary_total">总计 <b>{{ batchResult.total }}</b> 条</span>
          <el-tag type="success">成功 {{ batchResult.success }}</el-tag>
          <el-tag :type="batchResult.failed ? 'danger' : 'info'">失败 {{ batchResult.failed }}</el-tag>
        </div>

        <el-alert
            v-if="!batchResult.failed"
            type="success"
            :closable="false"
            show-icon
            title="全部处理成功"
        />

        <el-table v-else :data="batchErrorRows" max-height="300" border size="small">
          <el-table-column type="index" label="#" width="50" align="center"/>
          <el-table-column label="订单号" min-width="170">
            <template #default="{ row }">
              {{ row.order_no || row.order_id || '-' }}
            </template>
          </el-table-column>
          <el-table-column prop="message" label="失败原因" min-width="260" show-overflow-tooltip/>
        </el-table>
      </template>
      <template #footer>
        <el-button type="primary" @click="batchDialogVisible = false">知道了</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.order_page {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.order_toolbar {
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

.selected_tip {
  margin-left: auto;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.batch_summary {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.batch_summary .summary_total {
  color: var(--el-text-color-regular);
  font-size: 14px;
}

.order_table_wrap {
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

.order_pagination {
  flex-shrink: 0;
  display: flex;
  justify-content: flex-end;
  padding: 8px;
}
</style>