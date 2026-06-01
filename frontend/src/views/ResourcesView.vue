<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import api from '../api'
import { useUserStore } from '../stores/user'
import { useEventStore } from '../stores/event'
import MindMapViewer from '../components/resource/MindMapViewer.vue'
import QuizCard from '../components/resource/QuizCard.vue'
import PptViewer from '../components/resource/PptViewer.vue'
import { ElMessage } from 'element-plus'

const userStore = useUserStore()
const eventStore = useEventStore()

const resources = ref<any[]>([])
const typeFilter = ref('')
const loading = ref(false)
const selected = ref<any>(null)
const showGenDialog = ref(false)
const genTopic = ref('')
const genTypes = ref<string[]>(['article'])
const genLoading = ref(false)
let pollTimer: ReturnType<typeof setInterval> | null = null

const TYPE_ORDER = ['quiz', 'ppt', 'article', 'code', 'mindmap', 'video', 'evaluation']

const groupedResources = computed(() => {
  const groups: { type: string; label: string; items: any[] }[] = []
  for (const t of TYPE_ORDER) {
    const filtered = typeFilter.value ? resources.value.filter(r => r.resource_type === typeFilter.value) : resources.value
    const groupItems = filtered.filter(r => r.resource_type === t)
    if (groupItems.length > 0) {
      groups.push({ type: t, label: typeLabel(t), items: groupItems })
    }
  }
  return groups
})

const genTypeOptions = [
  { value: 'article', label: '文章' },
  { value: 'quiz', label: '题库' },
  { value: 'code', label: '代码' },
  { value: 'mindmap', label: '思维导图' },
  { value: 'ppt', label: 'PPT课件' },
]

function startPoll() {
  loadResources()
  pollTimer = setInterval(loadResources, 30000)
}

onMounted(() => {
  if (userStore.userId) startPoll()
  eventStore.connect(userStore.userId || 'user_default')
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})

watch(() => eventStore.lastEvent, (evt) => {
  if (evt?.event === 'resource.created') loadResources()
})

watch(() => userStore.userId, (newId) => {
  if (newId) startPoll()
  else if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
})

async function loadResources() {
  if (!userStore.userId) return
  loading.value = true
  try {
    const params: any = { user_id: userStore.userId }
    if (typeFilter.value) params.resource_type = typeFilter.value
    const r = await api.get('/resources', { params })
    resources.value = r.data.items || []
  } catch { resources.value = [] }
  finally { loading.value = false }
}

async function startGenerate() {
  if (!genTopic.value.trim()) { ElMessage.warning('请输入主题'); return }
  if (genTypes.value.length === 0) { ElMessage.warning('请选择类型'); return }
  genLoading.value = true
  try {
    await api.post('/resources/generate', null, {
      params: { user_id: userStore.userId, topic: genTopic.value.trim(), resource_types: genTypes.value.join(',') }
    })
    ElMessage.success('资源生成完成')
    showGenDialog.value = false
    genTopic.value = ''
    genTypes.value = ['article']
    loadResources()
  } catch { ElMessage.error('生成失败') }
  finally { genLoading.value = false }
}

function viewResource(r: any) { selected.value = r }

function typeLabel(t: string) {
  const map: Record<string, string> = { article: '文章', quiz: '题库', code: '代码', mindmap: '思维导图', ppt: '课件', video: '视频', evaluation: '评估' }
  return map[t] || t
}

function typeTag(t: string) {
  const map: Record<string, string> = { article: '', quiz: 'warning', code: 'success', mindmap: 'info', ppt: 'danger', video: '', evaluation: 'info' }
  return map[t] || ''
}
</script>

<template>
  <div class="resources-view">
    <h2 class="page-title">学习资源</h2>

    <div class="toolbar">
      <el-select v-model="typeFilter" placeholder="全部类型" @change="loadResources" style="width: 160px">
        <el-option label="全部" value="" />
        <el-option v-for="t in TYPE_ORDER" :key="t" :label="typeLabel(t)" :value="t" />
      </el-select>
      <el-button @click="loadResources" style="margin-left: 8px">刷新</el-button>
      <el-button type="primary" @click="showGenDialog = true" style="margin-left: auto">+ 生成资源</el-button>
    </div>

    <div v-if="loading" v-loading="loading" class="loading-box" />

    <div v-else-if="selected" class="detail-view">
      <el-button @click="selected = null" style="margin-bottom: 16px">返回列表</el-button>
      <QuizCard v-if="selected.resource_type === 'quiz'" :content="selected.content" :resourceId="selected.id" :userId="userStore.userId" />
      <MindMapViewer v-else-if="selected.resource_type === 'mindmap'" :markdown="selected.content?.markdown || ''" />
      <PptViewer v-else-if="selected.resource_type === 'ppt'" :content="selected.content" />
      <div v-else class="text-content">
        <pre>{{ typeof selected.content === 'string' ? selected.content : JSON.stringify(selected.content, null, 2) }}</pre>
      </div>
    </div>

    <div v-else class="resource-sections">
      <el-empty v-if="resources.length === 0" description="暂无资源，点击「+ 生成资源」开始" />

      <div v-for="group in groupedResources" :key="group.type" class="resource-section">
        <div class="section-header">
          <el-tag :type="typeTag(group.type)" size="small">{{ group.label }}</el-tag>
          <span class="section-count">{{ group.items.length }}个</span>
        </div>
        <div class="resource-list">
          <div v-for="r in group.items" :key="r.id" class="resource-card" @click="viewResource(r)">
            <div class="card-header">
              <span class="card-date">{{ r.created_at?.slice(0, 10) }}</span>
            </div>
            <h4 class="card-title">{{ r.title }}</h4>
          </div>
        </div>
      </div>
    </div>

    <el-dialog v-model="showGenDialog" title="生成学习资源" width="480px">
      <el-form label-width="80px">
        <el-form-item label="主题">
          <el-input v-model="genTopic" placeholder="例如：Python装饰器" />
        </el-form-item>
        <el-form-item label="资源类型">
          <el-checkbox-group v-model="genTypes">
            <el-checkbox v-for="o in genTypeOptions" :key="o.value" :value="o.value">{{ o.label }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showGenDialog = false">取消</el-button>
        <el-button type="primary" :loading="genLoading" @click="startGenerate">生成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.resources-view { max-width: 900px; }
.page-title { margin-bottom: 24px; color: #303133; }
.toolbar { display: flex; align-items: center; margin-bottom: 20px; }
.loading-box { height: 200px; }

.resource-sections { display: flex; flex-direction: column; gap: 24px; }

.resource-section { }

.section-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid #ebeef5;
}

.section-count { font-size: 12px; color: #c0c4cc; }

.resource-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }

.resource-card {
  background: #fff; border-radius: 8px; border: 1px solid #e4e7ed; padding: 16px;
  cursor: pointer; transition: box-shadow 0.2s;
}
.resource-card:hover { box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08); }

.card-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.card-date { font-size: 12px; color: #c0c4cc; }
.card-title { margin: 0; color: #303133; font-size: 15px; line-height: 1.5; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.text-content { background: #fff; border-radius: 8px; border: 1px solid #e4e7ed; padding: 20px; }
.text-content pre { white-space: pre-wrap; word-break: break-word; color: #303133; line-height: 1.7; margin: 0; }
</style>
