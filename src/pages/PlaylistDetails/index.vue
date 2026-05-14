<template>
  <div class="w-full">
    <!-- 歌单介绍 -->
    <div class="flex mb-4">
      <div class="img">
        <el-image :src="playlistDetails.coverImgUrl" lazy class="w-40 h-40 rounded-xl">
          <template #placeholder>
            <div class="image-slot">加载中<span class="dot">...</span></div>
          </template>
        </el-image>
      </div>
      <div class="flex-1 ml-8">
        <!-- 标题 -->
        <div class="flex items-center mb-4">
          <span class="h-6 w-16 text-red-500 text-sm text-center border border-red-500 rounded-md mr-2">歌单</span>
          <span class="text-2xl font-bold text-black">{{ playlistDetails.name }}</span>
        </div>
        <!-- 作者信息 -->
        <div class="flex items-center mb-4">
          <el-image :src="playlistDetails.creator.backgroundUrl" class="h-8 w-8 mr-2">
            <template #placeholder>
              <div class="image-slot">加载中<span class="dot">...</span></div>
            </template>
          </el-image>
          <span class="text-blue-500 cursor-pointer mr-2" @click="toUserDetails(playlistDetails.creator.userId)">
            {{ playlistDetails.creator.nickname }}
          </span>
          <span class="text-xs text-gray-600"> {{ timestampToDate(playlistDetails.createTime) }}创建</span>
        </div>
        <!-- 操作 -->
        <div class="mb-4">
          <el-button type="danger" @click="playAll" id="playAll">
            <i class="iconfont icon-24gl-playCircle text-xl"></i>
            <span class="ml-2">播放全部</span>
          </el-button>
          <el-button type="danger" :plain="!subscribed" @click="toggleSubscribe">
            <i class="iconfont icon-shoucang"></i>
            <span class="ml-2">收藏</span>
          </el-button>
          <el-button v-if="canEditPlaylist" plain @click="openEditPlaylist">
            <el-icon><Edit /></el-icon>
            <span class="ml-2">编辑歌单</span>
          </el-button>
        </div>
        <!-- 歌曲数量和播放量 -->
        <div class="flex text-sm text-gray-600">
          <div class="mr-4">歌曲：{{ playlistDetails.trackCount }}首</div>
          <div>
            播放量: {{ formatPlayCount(playlistDetails.playCount) }} 次
          </div>
        </div>
      </div>
    </div>
    <el-tabs v-model="selectedTag" v-loading="isLoading">
      <el-tab-pane label="歌单歌曲" name="songs">
        <CSonglist :songlist="songlist" />
      </el-tab-pane>
      <el-tab-pane v-if="!isSystemPlaylist && !isNeteaseSourcePlaylist" label="歌单评论" name="comments">
        <CComments :type="'playlist'" :id="id" />
      </el-tab-pane>
      <el-tab-pane label="歌单描述" name="descrip">
        <div class="text-sm text-gray-700 leading-relaxed tracking-wider indent-8">{{ playlistDetails.description }}
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 回到顶部 -->
    <el-backtop target=".w-full" :bottom="120"></el-backtop>

    <el-dialog v-model="isEditPlaylistDialogVisible" title="编辑歌单" width="460px" append-to-body>
      <el-form :model="editPlaylistForm" label-width="78px">
        <el-form-item label="歌单名">
          <el-input v-model="editPlaylistForm.name" placeholder="歌单名称" />
        </el-form-item>
        <el-form-item label="简介">
          <el-input v-model="editPlaylistForm.description" type="textarea" :rows="3" placeholder="设置歌单简介" />
        </el-form-item>
        <el-form-item label="封面">
          <div class="playlist-cover-editor">
            <el-upload
              class="playlist-cover-uploader"
              action="/sys-api/music/playlists/cover/upload/"
              :headers="uploadHeaders"
              :show-file-list="false"
              :on-success="handleCoverSuccess"
              accept="image/*"
            >
              <img v-if="editPlaylistForm.coverImgUrl" :src="editPlaylistForm.coverImgUrl" class="playlist-cover-img" />
              <el-icon v-else class="playlist-cover-icon"><Plus /></el-icon>
            </el-upload>
            <div class="cover-inputs">
              <el-input v-model="editPlaylistForm.coverImgUrl" placeholder="粘贴图片 URL；清空后默认取第一首歌封面" />
              <el-button plain @click="editPlaylistForm.coverImgUrl = ''">使用默认封面</el-button>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="isEditPlaylistDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEditPlaylist">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { playlistDetailsApi, songDetailsApi } from '@/api/playlist'
import { sysExternalPlaylistDetailsApi, sysPlaylistDetailsApi, sysToggleFavoritePlaylistApi, sysUpdatePlaylistApi } from '@/api/user'
import { timestampToDate } from '@/utils/time'
import { formatPlayCount } from '@/utils/format'
import { usePlayerStore } from '@/stores/player'
import CSonglist from '@/components/common/CSonglist.vue'
import CComments from '@/components/common/CComments.vue'
import { ElMessage } from 'element-plus'
import { Edit, Plus } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const store = usePlayerStore()
const userStore = useUserStore()

const isLoading = ref(true)

const id = computed(() => route.params.id)
const isSystemPlaylist = computed(() => {
  return !!localStorage.getItem('token') && typeof id.value === 'string' && String(id.value).includes('-')
})
const isNeteaseSourcePlaylist = computed(() => {
  return !!localStorage.getItem('token') && !isSystemPlaylist.value
})

const selectedTag = ref('songs')

// 歌单详情
const playlistDetails: any = ref({
  coverImgUrl: '',
  creator: ''
})
// 歌单中的音乐
const songlist = ref()

const subscribed = ref(false)
const isEditPlaylistDialogVisible = ref(false)
const editPlaylistForm = ref({ name: '', description: '', coverImgUrl: '' })
const uploadHeaders = computed(() => ({
  Authorization: `Bearer ${localStorage.getItem('token')}`,
}))
const canEditPlaylist = computed(() => {
  return isSystemPlaylist.value && String(playlistDetails.value.creator?.userId || '') === String(userStore.uid)
})

// 根据id获取歌单详情
async function getPlaylistDetails() {
  isLoading.value = true
  if (isSystemPlaylist.value || isNeteaseSourcePlaylist.value) {
    const res: any = isSystemPlaylist.value
      ? await sysPlaylistDetailsApi(id.value)
      : await sysExternalPlaylistDetailsApi(id.value)
    playlistDetails.value = {
      ...res.playlist,
      coverImgUrl: res.playlist.coverImgUrl || '/logo.svg',
      creator: res.playlist.creator || {},
      trackIds: res.playlist.trackIds || [],
    }
    subscribed.value = res.playlist.subscribed
    songlist.value = res.playlist.tracks || []
    isLoading.value = false
    return
  }
  const res: any = await playlistDetailsApi(id.value)
  // 歌单信息
  playlistDetails.value = res.playlist
  // 收藏状态
  subscribed.value = res.playlist.subscribed
  // 获取歌单中的歌曲信息
  await getSongDetails()
  isLoading.value = false
}

// 收藏或取消收藏歌单
async function toggleSubscribe() {
  if (!localStorage.getItem('token')) {
    ElMessage.warning('请先登录本系统账号')
    return
  }
  const res: any = await sysToggleFavoritePlaylistApi({
    source: isSystemPlaylist.value ? 'system' : 'netease',
    id: id.value as string,
    name: playlistDetails.value.name,
    description: playlistDetails.value.description,
    coverImgUrl: playlistDetails.value.coverImgUrl,
    playCount: playlistDetails.value.playCount || 0,
    trackCount: playlistDetails.value.trackCount || 0,
    creatorName: playlistDetails.value.creator?.nickname,
  })
  subscribed.value = res.favorited
  ElMessage.success(res.favorited ? '收藏成功' : '取消收藏成功')
}

function openEditPlaylist() {
  editPlaylistForm.value = {
    name: playlistDetails.value.name || '',
    description: playlistDetails.value.description || '',
    coverImgUrl: playlistDetails.value.coverImgUrl || '',
  }
  isEditPlaylistDialogVisible.value = true
}

function handleCoverSuccess(res: any) {
  if (res.code === 200) {
    editPlaylistForm.value.coverImgUrl = res.url
    ElMessage.success('歌单封面上传成功')
  } else {
    ElMessage.error(res.message || '歌单封面上传失败')
  }
}

async function submitEditPlaylist() {
  if (!editPlaylistForm.value.name.trim()) {
    ElMessage.warning('歌单名不能为空')
    return
  }
  const res: any = await sysUpdatePlaylistApi(id.value, {
    name: editPlaylistForm.value.name.trim(),
    description: editPlaylistForm.value.description,
    coverImgUrl: editPlaylistForm.value.coverImgUrl,
  })
  playlistDetails.value = {
    ...res.playlist,
    coverImgUrl: res.playlist.coverImgUrl || '/logo.svg',
    creator: res.playlist.creator || {},
    trackIds: res.playlist.trackIds || [],
  }
  isEditPlaylistDialogVisible.value = false
  ElMessage.success('歌单已更新')
}

// 根据trackIds查询每曲音乐详情
async function getSongDetails() {
  if (isSystemPlaylist.value) return
  const ids: any = []
  playlistDetails.value.trackIds.forEach((trackId: { id: number }) => {
    ids.push(trackId.id)
  })
  const res: any = await songDetailsApi(ids)
  songlist.value = res.songs
}

async function playAll() {
  // 切换到本歌单
  if (songlist.value != store.playlist) {
    store.playlist = songlist.value
  }
  store.index = 0
  store.isPlaying = false
  store.updateCurSong()
}

function toUserDetails(id: number) {
  router.push({
    name: 'userDetails',
    params: { id }
  })
}


onMounted(() => {
  getPlaylistDetails()
})
</script>

<style lang="less" scoped>
.playlist-cover-editor {
  width: 100%;
  display: flex;
  gap: 12px;
  align-items: center;

  .cover-inputs {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
}

.playlist-cover-uploader :deep(.el-upload) {
  width: 96px;
  height: 96px;
  border: 1px dashed var(--el-border-color);
  border-radius: 8px;
  cursor: pointer;
  overflow: hidden;
}

.playlist-cover-img {
  width: 96px;
  height: 96px;
  display: block;
  object-fit: cover;
}

.playlist-cover-icon {
  width: 96px;
  height: 96px;
  font-size: 28px;
  color: #8c939d;
}
</style>
