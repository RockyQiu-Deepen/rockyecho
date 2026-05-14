<template>
  <!-- 封装歌单/专辑列表显示 -->
  <div :class="['w-full grid gap-6', gridClass]">
    <div
      v-for="item in playlists"
      :key="item.id"
      class="relative cursor-pointer font-black overflow-hidden transition-transform duration-300 hover:scale-105"
      @click="toDetailsPage(item.id)"
    >
      <!-- 图片部分 -->
      <div class="w-full aspect-square overflow-hidden">
        <el-image :src="optimizeImageUrl(item.picUrl, 250, 250)" class="w-full h-full object-cover" lazy>
          <template #placeholder>
            <div class="w-full h-full flex items-center justify-center bg-gray-100">
              加载中<span class="dot">...</span>
            </div>
          </template>
        </el-image>
      </div>

      <!-- 歌单介绍 -->
      <div class="bg-gradient-to-r from-gray-800 to-gray-900 text-white p-2">
        <span class="text-sm font-medium line-clamp-2 block h-[2.5rem]">{{ item.name }}</span>
      </div>

      <!-- 播放量 -->
      <div v-if="item.playCount" class="absolute top-2 right-2 text-white text-md font-black">
        {{ formatPlayCount(item.playCount) }}
      </div>
      <el-button
        v-if="editable"
        class="editBtn"
        type="primary"
        circle
        size="small"
        title="编辑歌单"
        @click.stop="emit('edit', item)"
      >
        <el-icon><Edit /></el-icon>
      </el-button>
      <el-button
        v-if="type !== 'album' && !editable"
        class="favoriteBtn"
        :type="item.favorited || item.subscribed ? 'danger' : 'default'"
        circle
        size="small"
        @click.stop="toggleFavorite(item)"
      >
        <i class="iconfont icon-shoucang"></i>
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { computed } from 'vue'
import { formatPlayCount } from '@/utils/format'
import { optimizeImageUrl } from '@/utils/img'
import { sysToggleFavoritePlaylistApi } from '@/api/user'
import { ElMessage } from 'element-plus'
import { Edit } from '@element-plus/icons-vue'

const router = useRouter()
const { playlists, type = 'playlist', editable = false, columns } = defineProps<{
  playlists: any[]
  type?: string
  editable?: boolean
  columns?: 4 | 6
}>()
const emit = defineEmits<{
  (event: 'edit', item: any): void
}>()

const gridClass = computed(() => {
  if (columns === 4) return 'grid-cols-2 md:grid-cols-4'
  return 'grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6'
})

function toDetailsPage(id: number | string) {
  const item = playlists.find((playlist: any) => playlist.id === id)
  const targetId = item?.source === 'netease' ? item.externalId : id
  // 传入album跳转albumDetails，否则都跳转playlistDetails
  router.push({
    name: type == 'album' ? 'albumDetails' : 'playlistDetails',
    params: { id: targetId },
  })
}

async function toggleFavorite(item: any) {
  if (!localStorage.getItem('token')) {
    ElMessage.warning('请先登录本系统账号')
    return
  }
  const source = item.source === 'netease' || item.externalId ? 'netease' : 'system'
  const res: any = await sysToggleFavoritePlaylistApi({
    source,
    id: source === 'netease' ? item.externalId || item.id : item.id,
    name: item.name,
    description: item.description,
    coverImgUrl: item.coverImgUrl || item.picUrl,
    playCount: item.playCount || 0,
    trackCount: item.trackCount || 0,
    creatorName: item.creator?.nickname,
  })
  item.favorited = res.favorited
  item.subscribed = res.favorited
  ElMessage.success(res.favorited ? '已收藏歌单' : '已取消收藏')
}
</script>

<style lang="less" scoped>
.favoriteBtn {
  position: absolute;
  right: 8px;
  bottom: 48px;
  opacity: 0.92;
}

.editBtn {
  position: absolute;
  right: 8px;
  bottom: 48px;
  opacity: 0.92;
}
</style>
