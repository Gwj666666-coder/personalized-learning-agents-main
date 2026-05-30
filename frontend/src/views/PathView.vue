<script setup lang="ts">
import { ref, watch } from 'vue'
import api from '../api'
import { useUserStore } from '../stores/user'

const userStore = useUserStore()

const path = ref<any>(null)
const loading = ref(false)
const userIdInput = ref(userStore.userId || '')

function login() {
  userStore.setUserId(userIdInput.value)
}

async function loadPath() {
  if (!userStore.userId) return
  loading.value = true
  try {
    const r = await api.get('/path', { params: { user_id: userStore.userId } })
    if (r.data.found) {
      path.value = r.data
    } else {
      path.value = null
    }
  } catch {
    path.value = null
  } finally {
    loading.value = false
  }
}

watch(() => userStore.userId, (newId) => {
  if (newId) loadPath()
}, { immediate: true })
</script>

<template>
  <div class="path-view">
    <h2 class="page-title">学习路径</h2>

    <div v-if="!userStore.userId" class="login-row">
      <el-input v-model="userIdInput" placeholder="输入 user_id" style="width: 240px" />
      <el-button type="primary" @click="login" style="margin-left: 12px">查询</el-button>
    </div>

    <div v-else-if="loading" v-loading="loading" class="loading-box" />

    <div v-else-if="!path" class="empty-box">
      <el-empty description="该用户暂无学习路径" />
    </div>

    <div v-else class="timeline">
      <el-timeline>
        <el-timeline-item
          v-for="step in path.steps"
          :key="step.order"
          :timestamp="'步骤 ' + step.order + (step.duration ? ' · ' + step.duration : '')"
          placement="top"
        >
          <el-card>
            <h4>{{ step.title }}</h4>
            <p class="step-desc">{{ step.description }}</p>

            <div v-if="step.checkpoint" class="checkpoint">
              <el-icon><CircleCheckFilled /></el-icon>
              <span>{{ step.checkpoint }}</span>
            </div>

            <div v-if="step.resources?.length" class="step-resources">
              <span class="res-label">推荐资源：</span>
              <el-tag v-for="res in step.resources" :key="res" size="small" style="margin: 2px 4px">{{ res }}</el-tag>
            </div>
          </el-card>
        </el-timeline-item>
      </el-timeline>
    </div>
  </div>
</template>

<style scoped>
.path-view { max-width: 700px; }
.page-title { margin-bottom: 24px; color: #303133; }
.login-row { display: flex; align-items: center; margin-bottom: 24px; }
.loading-box { height: 200px; }
.empty-box { margin-top: 40px; }

.timeline { margin-top: 8px; }

.step-desc {
  color: #606266;
  line-height: 1.8;
  margin: 8px 0;
}

.checkpoint {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 10px 12px;
  background: #f0f9eb;
  border-radius: 4px;
  margin-top: 12px;
  color: #67c23a;
  font-size: 13px;
}

.step-resources {
  margin-top: 12px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}

.res-label {
  font-size: 12px;
  color: #909399;
  margin-right: 4px;
}
</style>
