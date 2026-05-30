<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import api from '../api'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'

const userStore = useUserStore()
const loading = ref(false)
const items = ref<any[]>([])

async function loadMistakes() {
  if (!userStore.userId) return
  loading.value = true
  try {
    const r = await api.get('/mistakes', { params: { user_id: userStore.userId } })
    items.value = r.data.items || []
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}

async function removeItem(id: number) {
  try {
    await api.delete(`/mistakes/${id}`, { params: { user_id: userStore.userId } })
    ElMessage.success('已移除')
    loadMistakes()
  } catch {
    ElMessage.error('移除失败')
  }
}

async function clearAll() {
  try {
    await api.delete('/mistakes', { params: { user_id: userStore.userId } })
    ElMessage.success('错题本已清空')
    loadMistakes()
  } catch {
    ElMessage.error('清空失败')
  }
}

onMounted(() => {
  loadMistakes()
})

watch(() => userStore.userId, () => {
  loadMistakes()
})

function reasonText(reason: string) {
  if (reason === 'manual_mark') return '手动标记'
  if (reason === 'auto_wrong') return '自动错题'
  return reason
}
</script>

<template>
  <div class="mistake-view">
    <div class="header">
      <h2>错题本</h2>
      <div class="ops">
        <el-button @click="loadMistakes">刷新</el-button>
        <el-button type="danger" plain @click="clearAll">清空</el-button>
      </div>
    </div>

    <div v-loading="loading">
      <el-empty v-if="items.length === 0" description="暂无错题" />

      <div v-for="m in items" :key="m.id" class="m-card">
        <div class="m-head">
          <el-tag size="small" :type="m.reason === 'manual_mark' ? 'warning' : 'danger'">{{ reasonText(m.reason) }}</el-tag>
          <span class="m-time">{{ m.created_at?.replace('T', ' ').slice(0, 19) }}</span>
          <el-button size="small" text type="danger" @click="removeItem(m.id)">移除</el-button>
        </div>
        <div class="m-q">{{ m.question?.question || '题干缺失' }}</div>
        <div class="m-meta">
          <span>你的答案：<b>{{ m.user_answer || '-' }}</b></span>
          <span>正确答案：<b>{{ m.correct_answer || '-' }}</b></span>
        </div>
        <div class="m-exp" v-if="m.question?.explanation">解析：{{ m.question.explanation }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.mistake-view { max-width: 900px; }
.header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.header h2 { margin: 0; color: #303133; }
.ops { display: flex; gap: 8px; }

.m-card {
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 14px 16px;
  margin-bottom: 12px;
}
.m-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.m-time { color: #909399; font-size: 12px; flex: 1; }
.m-q { color: #303133; line-height: 1.6; margin-bottom: 8px; }
.m-meta { display: flex; gap: 20px; font-size: 13px; color: #606266; margin-bottom: 6px; }
.m-exp { font-size: 13px; color: #909399; line-height: 1.5; }
</style>
