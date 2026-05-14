<template>
  <div class="systemAdmin" v-loading="isLoading">
    <div class="header">
      <h2>系统管理</h2>
      <el-button type="primary" @click="refreshAll">刷新</el-button>
    </div>

    <div class="stats">
      <div v-for="item in statItems" :key="item.label" class="statItem">
        <span>{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
      </div>
    </div>

    <el-tabs v-model="activeTab">
      <el-tab-pane label="曲库管理" name="songs">
        <div class="panel">
          <el-form :model="songForm" label-width="90px" class="uploadForm">
            <el-form-item label="歌曲名称">
              <el-input v-model="songForm.title" placeholder="歌曲名称" />
            </el-form-item>
            <el-form-item label="歌手">
              <el-input v-model="songForm.artist_names" placeholder="多个歌手用逗号分隔" />
            </el-form-item>
            <el-form-item label="专辑">
              <el-input v-model="songForm.album_title" placeholder="专辑名称" />
            </el-form-item>
            <el-form-item label="流派">
              <el-input v-model="songForm.genre_names" placeholder="多个流派用逗号分隔" />
            </el-form-item>
            <el-form-item label="时长">
              <el-input-number v-model="songForm.duration" :min="0" :step="1" controls-position="right" />
              <span class="unit">秒</span>
            </el-form-item>
            <el-form-item label="封面">
              <el-input v-model="songForm.cover_image" placeholder="封面 URL" />
            </el-form-item>
            <el-form-item label="歌词">
              <el-input v-model="songForm.lyric" type="textarea" :rows="3" placeholder="[00:00.000] 歌词" />
            </el-form-item>
            <el-form-item label="音频文件">
              <el-upload
                ref="uploadRef"
                :auto-upload="false"
                :limit="1"
                :on-change="handleFileChange"
                :on-remove="handleFileRemove"
                accept="audio/*"
              >
                <el-button>选择文件</el-button>
              </el-upload>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="submitSong">上传歌曲</el-button>
              <el-button @click="resetSongForm">清空</el-button>
            </el-form-item>
          </el-form>

          <el-table :data="songs" stripe>
            <el-table-column prop="name" label="歌曲" min-width="150" />
            <el-table-column label="歌手" min-width="140">
              <template #default="scope">
                {{ scope.row.ar?.map((artist: any) => artist.name).join(' / ') || '未知歌手' }}
              </template>
            </el-table-column>
            <el-table-column prop="play_count" label="播放量" width="90" align="center" />
            <el-table-column prop="featureStatus" label="特征状态" width="100" align="center" />
            <el-table-column label="状态" width="110" align="center">
              <template #default="scope">
                <el-switch v-model="scope.row.is_active" @change="toggleSongActive(scope.row)" />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100" align="center">
              <template #default="scope">
                <el-button type="danger" link @click="deleteSong(scope.row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>

      <el-tab-pane label="用户管理" name="users">
        <el-table :data="users" stripe>
          <el-table-column prop="username" label="用户名" min-width="140" />
          <el-table-column prop="nickname" label="昵称" min-width="140" />
          <el-table-column prop="email" label="邮箱" min-width="180" />
          <el-table-column label="管理员" width="110" align="center">
            <template #default="scope">
              <el-switch v-model="scope.row.is_staff" @change="updateUser(scope.row, { is_staff: scope.row.is_staff })" />
            </template>
          </el-table-column>
          <el-table-column label="启用" width="100" align="center">
            <template #default="scope">
              <el-switch v-model="scope.row.is_active" @change="updateUser(scope.row, { is_active: scope.row.is_active })" />
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="推荐评估" name="evaluation">
        <div class="evaluationSummary">
          <div v-for="item in evaluationSummaryItems" :key="item.key" class="metricItem">
            <span>{{ item.label }}</span>
            <el-progress :percentage="toPercent(item.value)" :stroke-width="10" />
          </div>
        </div>
        <el-table :data="evaluationUsers" stripe>
          <el-table-column prop="nickname" label="用户" min-width="140" />
          <el-table-column prop="interactionCount" label="交互数" width="90" align="center" />
          <el-table-column label="协同权重α" width="120">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.alpha)" />
            </template>
          </el-table-column>
          <el-table-column label="候选集" width="180" align="center">
            <template #default="scope">
              <span class="subText">CF {{ scope.row.cfCandidateCount || 0 }} / SVD {{ scope.row.svdCandidateCount || 0 }}</span>
              <span class="subText">内容 {{ scope.row.contentCandidateCount || 0 }} / 融合 {{ scope.row.hybridCandidateCount || 0 }}</span>
            </template>
          </el-table-column>
          <el-table-column label="Precision@10" width="145">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.precisionAtK)" />
            </template>
          </el-table-column>
          <el-table-column label="Recall@10" width="135">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.recallAtK)" />
            </template>
          </el-table-column>
          <el-table-column label="nDCG@10" width="135">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.ndcgAtK)" />
            </template>
          </el-table-column>
          <el-table-column label="覆盖度" width="120">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.coverageAtK)" />
            </template>
          </el-table-column>
          <el-table-column label="多样性" width="120">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.diversityAtK)" />
            </template>
          </el-table-column>
          <el-table-column label="新颖度" width="120">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.noveltyAtK)" />
            </template>
          </el-table-column>
          <el-table-column label="推荐样本" min-width="260">
            <template #default="scope">
              <el-tag v-for="song in scope.row.recommendationTrace || scope.row.recommended" :key="song.id" class="songTag">
                {{ song.name }}{{ song.source ? ` · ${sourceLabel(song.source)}` : '' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="音乐分析" name="analysis">
        <div class="analysisToolbar">
          <div class="analysisSummary">
            <div v-for="item in analysisSummaryItems" :key="item.label" class="metricItem">
              <span>{{ item.label }}</span>
              <strong>{{ item.value }}</strong>
            </div>
          </div>
          <div class="analysisActions">
            <el-input-number v-model="analysisBatchLimit" :min="1" :max="50" controls-position="right" />
            <el-button type="primary" :loading="isAnalyzing" @click="batchAnalyzeMusic">批量分析</el-button>
          </div>
        </div>

        <el-table :data="analysisRows" stripe>
          <el-table-column label="歌曲" min-width="180">
            <template #default="scope">
              <strong>{{ scope.row.song?.name }}</strong>
              <span class="subText">{{ scope.row.song?.ar?.map((artist: any) => artist.name).join(' / ') || '未知歌手' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110" align="center">
            <template #default="scope">
              <el-tag :type="analysisStatusType(scope.row.featureStatus)">
                {{ scope.row.featureStatusText }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="向量维度" width="90" align="center" prop="embeddingDim" />
          <el-table-column label="解码" width="110" align="center">
            <template #default="scope">
              {{ scope.row.analysis?.decoder || '-' }}
            </template>
          </el-table-column>
          <el-table-column label="节奏" width="100" align="center">
            <template #default="scope">
              {{ scope.row.analysis?.tempoBpm || '-' }}<span v-if="scope.row.analysis?.tempoBpm"> BPM</span>
            </template>
          </el-table-column>
          <el-table-column label="能量" width="120">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.analysis?.rmsEnergy || 0)" />
            </template>
          </el-table-column>
          <el-table-column label="明亮度" width="120">
            <template #default="scope">
              <el-progress :percentage="toPercent(scope.row.analysis?.brightness || 0)" />
            </template>
          </el-table-column>
          <el-table-column label="频谱质心" width="120" align="center">
            <template #default="scope">
              {{ formatHz(scope.row.analysis?.spectralCentroidHz) }}
            </template>
          </el-table-column>
          <el-table-column label="标签" min-width="180">
            <template #default="scope">
              <el-tag v-for="tag in scope.row.analysis?.analysisTags || []" :key="tag" class="songTag" type="info">
                {{ tag }}
              </el-tag>
              <span v-if="!(scope.row.analysis?.analysisTags || []).length" class="subText">
                {{ scope.row.errorMessage || (scope.row.canAnalyze ? '待分析' : '暂无本地音频') }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" align="center">
            <template #default="scope">
              <el-button
                type="primary"
                link
                :disabled="!scope.row.canAnalyze"
                :loading="analyzingSongId === scope.row.song?.id"
                @click="analyzeSong(scope.row)"
              >
                分析
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="网易云数据源" name="netease">
        <div class="neteasePanel">
          <div class="sourceStatus">
            <el-avatar :src="neteaseSession.avatarUrl || undefined" :size="56" />
            <div class="sourceText">
              <strong>{{ neteaseSession.nickname || '未登录网易云数据源' }}</strong>
              <span>{{ neteaseSession.isActive ? '已作为系统数据源启用' : '用于获取推荐、VIP 可播 URL 与歌词' }}</span>
            </div>
            <el-button v-if="neteaseSession.isActive" type="danger" plain @click="logoutNetease">退出数据源</el-button>
          </div>

          <div class="qrLogin">
            <el-button type="primary" @click="startNeteaseQrLogin">生成登录二维码</el-button>
            <div v-if="neteaseQrImg" class="qrBox">
              <img :src="neteaseQrImg" alt="网易云登录二维码" />
              <span>{{ neteaseQrHint }}</span>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { ElMessage, type UploadFile, type UploadInstance } from 'element-plus'
import {
  sysAdminAnalyzeSongApi,
  sysAdminBatchAnalyzeMusicApi,
  sysAdminCreateSongApi,
  sysAdminDashboardApi,
  sysAdminDeleteSongApi,
  sysAdminMusicAnalysisApi,
  sysAdminNeteaseLogoutApi,
  sysAdminNeteaseQrCheckApi,
  sysAdminNeteaseQrCreateApi,
  sysAdminNeteaseQrKeyApi,
  sysAdminRecommendationEvaluationApi,
  sysAdminNeteaseStatusApi,
  sysAdminSongsApi,
  sysAdminUpdateSongApi,
  sysAdminUpdateUserApi,
  sysAdminUsersApi,
} from '@/api/admin'

const activeTab = ref('songs')
const isLoading = ref(false)
const uploadRef = ref<UploadInstance>()
const selectedFile = ref<File | null>(null)
const songs = ref<any[]>([])
const users = ref<any[]>([])
const stats = ref<any>({})
const evaluationSummary = ref<any>({})
const evaluationUsers = ref<any[]>([])
const analysisSummary = ref<any>({})
const analysisRows = ref<any[]>([])
const analysisBatchLimit = ref(10)
const isAnalyzing = ref(false)
const analyzingSongId = ref<string | number>('')
const neteaseSession = ref<any>({})
const neteaseQrImg = ref('')
const neteaseQrHint = ref('')
let neteaseCheckTimer: number | undefined = undefined

const songForm = ref({
  title: '',
  artist_names: '',
  album_title: '',
  genre_names: '',
  duration: 0,
  cover_image: '',
  lyric: '',
})

const statItems = computed(() => [
  { label: '用户', value: stats.value.users || 0 },
  { label: '歌曲', value: stats.value.songs || 0 },
  { label: '上架', value: stats.value.activeSongs || 0 },
  { label: '行为', value: stats.value.behaviors || 0 },
  { label: '收藏', value: stats.value.likes || 0 },
  { label: '播放', value: stats.value.playCount || 0 },
])

const evaluationSummaryItems = computed(() => [
  { key: 'precisionAtK', label: 'Precision@10', value: evaluationSummary.value.precisionAtK || 0 },
  { key: 'recallAtK', label: 'Recall@10', value: evaluationSummary.value.recallAtK || 0 },
  { key: 'ndcgAtK', label: 'nDCG@10', value: evaluationSummary.value.ndcgAtK || 0 },
  { key: 'coverageAtK', label: '覆盖度', value: evaluationSummary.value.coverageAtK || 0 },
  { key: 'diversityAtK', label: '多样性', value: evaluationSummary.value.diversityAtK || 0 },
  { key: 'noveltyAtK', label: '新颖度', value: evaluationSummary.value.noveltyAtK || 0 },
])

const analysisSummaryItems = computed(() => [
  { label: '曲库歌曲', value: analysisSummary.value.totalSongs || 0 },
  { label: '可分析', value: analysisSummary.value.analyzableSongs || 0 },
  { label: '已完成', value: analysisSummary.value.ready || 0 },
  { label: '待提取', value: analysisSummary.value.pending || 0 },
  { label: '失败', value: analysisSummary.value.failed || 0 },
  { label: '有指标', value: analysisSummary.value.analyzedWithMetrics || 0 },
])

function toPercent(value: number) {
  return Math.min(100, Math.round(Number(value || 0) * 100))
}

function formatHz(value?: number) {
  if (!value) return '-'
  return `${Math.round(Number(value))} Hz`
}

function analysisStatusType(status: string) {
  if (status === 'ready') return 'success'
  if (status === 'failed') return 'danger'
  if (status === 'skipped') return 'warning'
  return 'info'
}

function sourceLabel(source: string) {
  if (source === 'hybrid') return '混合'
  if (source === 'collaborative') return '协同'
  if (source === 'content') return '内容'
  return '兜底'
}

function handleFileChange(file: UploadFile) {
  selectedFile.value = file.raw || null
}

function handleFileRemove() {
  selectedFile.value = null
}

function resetSongForm() {
  songForm.value = {
    title: '',
    artist_names: '',
    album_title: '',
    genre_names: '',
    duration: 0,
    cover_image: '',
    lyric: '',
  }
  selectedFile.value = null
  uploadRef.value?.clearFiles()
}

async function submitSong() {
  if (!songForm.value.title) {
    ElMessage.warning('歌曲名称不能为空')
    return
  }
  const formData = new FormData()
  Object.entries(songForm.value).forEach(([key, value]) => {
    formData.append(key, String(value ?? ''))
  })
  if (selectedFile.value) {
    formData.append('file_url', selectedFile.value)
  }
  await sysAdminCreateSongApi(formData)
  ElMessage.success('歌曲已保存')
  resetSongForm()
  await refreshAll()
}

async function toggleSongActive(song: any) {
  await sysAdminUpdateSongApi(song.id, { is_active: song.is_active })
  ElMessage.success(song.is_active ? '已上架' : '已下架')
}

async function deleteSong(song: any) {
  await sysAdminDeleteSongApi(song.id)
  ElMessage.success('已删除')
  await refreshAll()
}

async function updateUser(user: any, data: any) {
  await sysAdminUpdateUserApi(user.id, data)
  ElMessage.success('用户状态已更新')
}

async function analyzeSong(row: any) {
  const songId = row.song?.id
  if (!songId) return
  analyzingSongId.value = songId
  try {
    const res: any = await sysAdminAnalyzeSongApi(songId, { force: true })
    const nextRow = res.row
    const index = analysisRows.value.findIndex((item) => item.song?.id === songId)
    if (index >= 0 && nextRow) {
      analysisRows.value[index] = nextRow
    }
    ElMessage.success('音乐分析已完成')
    await refreshAnalysis()
  } finally {
    analyzingSongId.value = ''
  }
}

async function batchAnalyzeMusic() {
  isAnalyzing.value = true
  try {
    const res: any = await sysAdminBatchAnalyzeMusicApi({ limit: analysisBatchLimit.value })
    ElMessage.success(`已分析 ${res.processed || 0} 首歌曲`)
    await refreshAnalysis()
  } finally {
    isAnalyzing.value = false
  }
}

async function refreshAnalysis() {
  const analysisRes: any = await sysAdminMusicAnalysisApi()
  analysisSummary.value = analysisRes.summary || {}
  analysisRows.value = analysisRes.rows || []
}

async function refreshAll() {
  isLoading.value = true
  try {
    const [dashboardRes, songRes, userRes, evaluationRes, analysisRes, neteaseRes]: any = await Promise.all([
      sysAdminDashboardApi(),
      sysAdminSongsApi(),
      sysAdminUsersApi(),
      sysAdminRecommendationEvaluationApi(),
      sysAdminMusicAnalysisApi(),
      sysAdminNeteaseStatusApi(),
    ])
    stats.value = dashboardRes.stats || {}
    songs.value = songRes.songs || []
    users.value = userRes.users || []
    evaluationSummary.value = evaluationRes.summary || {}
    evaluationUsers.value = evaluationRes.users || []
    analysisSummary.value = analysisRes.summary || {}
    analysisRows.value = analysisRes.rows || []
    neteaseSession.value = neteaseRes.session || {}
  } finally {
    isLoading.value = false
  }
}

function clearNeteaseTimer() {
  if (neteaseCheckTimer) {
    clearInterval(neteaseCheckTimer)
    neteaseCheckTimer = undefined
  }
}

async function startNeteaseQrLogin() {
  clearNeteaseTimer()
  const keyRes: any = await sysAdminNeteaseQrKeyApi()
  const key = keyRes.data?.unikey
  if (!key) {
    ElMessage.error('二维码 key 获取失败')
    return
  }
  const qrRes: any = await sysAdminNeteaseQrCreateApi(key)
  neteaseQrImg.value = qrRes.data?.qrimg || ''
  neteaseQrHint.value = '请使用网易云音乐 App 扫码'
  neteaseCheckTimer = window.setInterval(async () => {
    const res: any = await sysAdminNeteaseQrCheckApi(key)
    if (res.code === 800) {
      clearNeteaseTimer()
      neteaseQrHint.value = '二维码已过期，请重新生成'
      ElMessage.warning('网易云二维码已过期')
    } else if (res.code === 802) {
      neteaseQrHint.value = '扫码成功，请在手机上确认'
    } else if (res.code === 803) {
      clearNeteaseTimer()
      neteaseQrHint.value = '登录成功'
      ElMessage.success('网易云数据源登录成功')
      await refreshAll()
    }
  }, 1200)
}

async function logoutNetease() {
  clearNeteaseTimer()
  await sysAdminNeteaseLogoutApi()
  neteaseQrImg.value = ''
  neteaseQrHint.value = ''
  ElMessage.success('已退出网易云数据源')
  await refreshAll()
}

refreshAll()

onUnmounted(() => {
  clearNeteaseTimer()
})
</script>

<style lang="less" scoped>
.systemAdmin {
  width: 100%;
  padding: 0 1rem 5rem;

  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 1rem;

    h2 {
      margin: 0;
      font-size: 24px;
      font-weight: 700;
      color: #111827;
    }
  }

  .stats {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 1rem;

    .statItem {
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 12px;
      background: #fff;

      span {
        display: block;
        font-size: 13px;
        color: #6b7280;
      }

      strong {
        display: block;
        margin-top: 6px;
        font-size: 22px;
        color: #111827;
      }
    }
  }

  .panel {
    display: grid;
    grid-template-columns: 360px minmax(0, 1fr);
    gap: 24px;
    align-items: flex-start;
  }

  .evaluationSummary {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 16px;

    .metricItem {
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 12px;
      background: #fff;

      span {
        display: block;
        margin-bottom: 8px;
        color: #374151;
        font-size: 13px;
        font-weight: 600;
      }
    }
  }

  .analysisToolbar {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 16px;
  }

  .analysisSummary {
    flex: 1;
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 12px;

    .metricItem {
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 12px;
      background: #fff;

      span {
        display: block;
        margin-bottom: 6px;
        color: #6b7280;
        font-size: 13px;
      }

      strong {
        color: #111827;
        font-size: 22px;
      }
    }
  }

  .analysisActions {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .subText {
    display: block;
    margin-top: 4px;
    color: #6b7280;
    font-size: 12px;
  }

  .songTag {
    margin: 0 6px 6px 0;
  }

  .uploadForm {
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 18px 18px 0 0;
    background: #fff;

    .unit {
      margin-left: 8px;
      color: #6b7280;
      font-size: 13px;
    }
  }

  .neteasePanel {
    max-width: 560px;

    .sourceStatus {
      display: flex;
      align-items: center;
      gap: 14px;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 16px;
      background: #fff;
      margin-bottom: 18px;
    }

    .sourceText {
      flex: 1;

      strong,
      span {
        display: block;
      }

      span {
        margin-top: 4px;
        color: #6b7280;
        font-size: 13px;
      }
    }

    .qrBox {
      margin-top: 16px;
      width: 220px;
      text-align: center;

      img {
        width: 220px;
        height: 220px;
      }

      span {
        display: block;
        margin-top: 8px;
        color: #6b7280;
        font-size: 13px;
      }
    }
  }
}

@media (max-width: 1280px) {
  .systemAdmin {
    .analysisToolbar {
      display: block;
    }

    .analysisSummary {
      grid-template-columns: repeat(3, minmax(0, 1fr));
      margin-bottom: 12px;
    }
  }
}
</style>
