<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted, computed } from 'vue'
import api from '../api'
import ProfileRadar from '../components/profile/ProfileRadar.vue'
import ProfileQuestionnaire from '../components/profile/ProfileQuestionnaire.vue'
import { useUserStore } from '../stores/user'
import { useEventStore } from '../stores/event'
import { ElMessage } from 'element-plus'

const userStore = useUserStore()
const eventStore = useEventStore()

const profile = ref<any>(null)
const loading = ref(false)
let pollTimer: ReturnType<typeof setInterval> | null = null

const showQuestionnaire = ref(false)
const showRebuildDialog = ref(false)
const rebuildLoading = ref(false)
const selectedCourse = ref<any>(null)

const abilityDims = ['知识记忆', '逻辑推理', '应用实践', '信息整合', '应试能力']

function startPoll() {
  loadProfile()
  pollTimer = setInterval(loadProfile, 30000)
}

onMounted(() => {
  if (userStore.userId) startPoll()
  eventStore.connect(userStore.userId || 'user_default')
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})

watch(() => eventStore.lastEvent, (evt) => {
  if (evt?.event === 'profile.updated') loadProfile()
  if (evt?.event === 'quiz.submitted') loadProfile()
})

watch(() => userStore.userId, (newId) => {
  if (newId) startPoll()
  else if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
})

async function loadProfile() {
  if (!userStore.userId) return
  loading.value = true
  try {
    const r = await api.get('/profile', { params: { user_id: userStore.userId } })
    if (r.data.found) profile.value = r.data.profile
    else profile.value = null
  } catch { profile.value = null }
  finally { loading.value = false }
}

function onQuestionnaireDone(p: any) {
  profile.value = p
  showQuestionnaire.value = false
  ElMessage.success('学习画像构建完成')
}

function onQuestionnaireCancel() {
  showQuestionnaire.value = false
}

async function doRebuildProfile() {
  rebuildLoading.value = true
  try {
    const r = await api.post('/profile/rebuild', null, { params: { user_id: userStore.userId } })
    ElMessage.success(`画像已重新构建（分析 ${r.data.data_sources?.conversations_analyzed || 0} 个对话、${r.data.data_sources?.quiz_records_analyzed || 0} 条答题记录、${r.data.data_sources?.mistakes_analyzed || 0} 条错题记录）`)
    showRebuildDialog.value = false
    loadProfile()
  } catch { ElMessage.error('智能重建失败，请手动构建') }
  finally { rebuildLoading.value = false }
}

const abilityRadarData = computed(() => {
  const scores = profile.value?.ability_scores || {}
  const data: Record<string, number> = {}
  for (const d of abilityDims) {
    data[d] = scores[d] || 0
  }
  return data
})

const courseRadarData = computed(() => {
  if (!selectedCourse.value) return {}
  const scores = selectedCourse.value.course_ability_scores || {}
  const data: Record<string, number> = {}
  for (const d of abilityDims) {
    data[d] = scores[d] || 0
  }
  return data
})
</script>

<template>
  <div class="profile-view">
    <h2 class="page-title">学习画像</h2>

    <div v-if="loading" v-loading="loading" class="loading-box" />

    <div v-else-if="!profile" class="empty-box">
      <el-empty description="该用户暂无画像数据">
        <el-button type="primary" @click="showQuestionnaire = true">开始构建画像</el-button>
      </el-empty>
    </div>

    <div v-else class="profile-detail">
      <div class="profile-header">
        <div>
          <el-tag size="large" type="primary">{{ profile.education_level || profile.grade || '-' }}</el-tag>
          <span style="margin-left:8px;color:#303133;font-weight:600">{{ profile.discipline || profile.major || '-' }}</span>
          <template v-if="profile.cross_disciplines?.length">
            <span style="color:#909399;font-size:12px;margin-left:8px">
              + {{ profile.cross_disciplines.join('、') }}
            </span>
          </template>
        </div>
        <div>
          <el-button size="small" @click="showQuestionnaire = true">重新填写问卷</el-button>
          <el-button type="warning" size="small" @click="showRebuildDialog = true">智能重建</el-button>
        </div>
      </div>

      <div v-if="profile.ability_summary" class="ability-summary">
        {{ profile.ability_summary }}
      </div>

      <div v-if="abilityRadarData && Object.keys(abilityRadarData).length" class="radar-section">
        <ProfileRadar
          :knowledgeBase="abilityRadarData"
          title="能力雷达图"
        />
      </div>

      <div v-if="profile.weak_courses?.length" class="courses-section">
        <h3>薄弱课程（{{ profile.weak_courses.length }}门）</h3>
        <div class="course-cards">
          <div
            v-for="c in profile.weak_courses" :key="c.name"
            :class="['course-card', { active: selectedCourse?.name === c.name }]"
            @click="selectedCourse = c"
          >
            <div class="cc-header">
              <span class="cc-name">{{ c.name }}</span>
              <el-tag size="small" :type="c.goal === '短期应试' ? 'danger' : c.goal === '长期应试' ? 'warning' : c.goal === '项目驱动' ? 'success' : ''">
                {{ c.goal }}
              </el-tag>
            </div>
            <div class="cc-points">{{ c.knowledge_points }}</div>
            <div class="cc-tags">
              <el-tag v-for="t in c.difficulty_types" :key="t" size="small" type="info">{{ t }}</el-tag>
            </div>
          </div>
        </div>
      </div>

      <div v-if="selectedCourse" class="course-detail">
        <h3>
          {{ selectedCourse.name }}
          <el-button size="small" text @click="selectedCourse = null" style="margin-left:8px">收起</el-button>
        </h3>
        <div class="cd-grid">
          <div class="cd-left">
            <ProfileRadar
              v-if="courseRadarData && Object.keys(courseRadarData).length"
              :knowledgeBase="courseRadarData"
              :title="selectedCourse.name + ' - 能力分布'"
            />
          </div>
          <div class="cd-right">
            <div class="cd-block">
              <span class="cd-label">薄弱知识点</span>
              <p>{{ selectedCourse.knowledge_points }}</p>
            </div>
            <div class="cd-block">
              <span class="cd-label">困难类型</span>
              <div class="cd-tags">
                <el-tag v-for="t in selectedCourse.difficulty_types" :key="t" size="small" type="info">{{ t }}</el-tag>
              </div>
            </div>
            <div class="cd-block">
              <span class="cd-label">影响范围</span>
              <div class="cd-tags">
                <el-tag v-for="i in selectedCourse.impacts" :key="i" size="small" type="warning">{{ i }}</el-tag>
              </div>
            </div>
            <div class="cd-block">
              <span class="cd-label">学习目标</span>
              <el-tag size="small" type="primary">{{ selectedCourse.goal }}</el-tag>
            </div>
            <div class="cd-block" v-if="selectedCourse.strategies?.length">
              <span class="cd-label">推荐策略</span>
              <div class="cd-tags">
                <el-tag v-for="s in selectedCourse.strategies" :key="s" size="small" type="success">{{ s }}</el-tag>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <ProfileQuestionnaire
      v-if="showQuestionnaire"
      @done="onQuestionnaireDone"
      @cancel="onQuestionnaireCancel"
    />

    <el-dialog v-model="showRebuildDialog" title="重新构建画像" width="500px">
      <p class="rebuild-hint">
        系统将从以下数据源综合分析，重新生成你的学习画像：
      </p>
      <ul class="rebuild-sources">
        <li><el-icon><component :is="'ChatDotRound'" /></el-icon> 历史对话记录</li>
        <li><el-icon><component :is="'EditPen'" /></el-icon> 答题记录与正确率</li>
        <li><el-icon><component :is="'WarningFilled'" /></el-icon> 错题本记录</li>
      </ul>
      <p class="rebuild-warn">
        <el-icon><component :is="'WarningFilled'" /></el-icon>
        此操作将删除当前画像并基于历史数据重新生成，不可撤销。
      </p>
      <template #footer>
        <el-button @click="showRebuildDialog = false">取消</el-button>
        <el-button type="warning" :loading="rebuildLoading" @click="doRebuildProfile">
          确认重建
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.profile-view { max-width: 960px; }
.page-title { margin-bottom: 24px; color: #303133; }
.loading-box { height: 200px; }
.empty-box { margin-top: 40px; }

.profile-detail { margin-top: 8px; }

.profile-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.ability-summary {
  background: #ecf5ff;
  border-radius: 8px;
  padding: 14px 18px;
  color: #409eff;
  font-size: 14px;
  line-height: 1.7;
  margin-bottom: 20px;
}

.radar-section { margin-bottom: 28px; }

.courses-section { margin-bottom: 28px; }
.courses-section h3 { color: #303133; margin-bottom: 16px; }

.course-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 14px;
}

.course-card {
  background: #fff;
  border-radius: 8px;
  border: 1px solid #e4e7ed;
  padding: 16px;
  cursor: pointer;
  transition: 0.2s;
}
.course-card:hover { box-shadow: 0 2px 12px rgba(0,0,0,0.08); }
.course-card.active { border-color: #409eff; background: #ecf5ff; }

.cc-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.cc-name { font-weight: 600; color: #303133; font-size: 15px; }
.cc-points { color: #606266; font-size: 13px; line-height: 1.5; margin-bottom: 10px; }
.cc-tags { display: flex; gap: 6px; flex-wrap: wrap; }

.course-detail {
  background: #fff;
  border-radius: 8px;
  border: 1px solid #e4e7ed;
  padding: 20px;
  margin-top: 8px;
}
.course-detail h3 { color: #303133; margin-bottom: 16px; }

.cd-grid { display: grid; grid-template-columns: 360px 1fr; gap: 24px; }

.cd-block { margin-bottom: 18px; }
.cd-label { display: block; font-size: 12px; color: #909399; margin-bottom: 6px; }
.cd-block p { color: #303133; font-size: 14px; line-height: 1.6; margin: 0; }
.cd-tags { display: flex; gap: 6px; flex-wrap: wrap; }

.rebuild-hint { color: #606266; font-size: 14px; line-height: 1.8; margin-bottom: 12px; }
.rebuild-sources { padding-left: 20px; margin: 0 0 16px; color: #303133; font-size: 14px; list-style: none; }
.rebuild-sources li { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; color: #409eff; }
.rebuild-warn { display: flex; align-items: center; gap: 6px; color: #e6a23c; font-size: 13px; padding: 10px 12px; background: #fdf6ec; border-radius: 4px; }
</style>
