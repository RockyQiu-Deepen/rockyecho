<template>
  <div class="discoveryPlaylist" ref="playlistContainer" @scroll="handleScroll">
    <div class="category">
      <el-button
        v-for="tag in playlistTags"
        :key="tag"
        :type="currentSelectedName === tag ? 'danger' : 'default'"
        plain
        @click="changeCategory(tag)"
      >
        {{ tag }}
      </el-button>
    </div>

    <div class="w-full" v-loading="loading">
      <CPlaylist :playlists="playlists" :type="'playlist'" />
      <div v-if="!loading && hasMore" class="loading-more">
        滚动到底部加载更多
      </div>
    </div>

    <el-backtop target=".discoveryPlaylist" :bottom="120"></el-backtop>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { sysDiscoveryPlaylistsApi } from '@/api/discovery'
import CPlaylist from '@/components/common/CPlaylist.vue'
import { debounce } from 'lodash-es'

const loading = ref(true)
const loadingMore = ref(false)
const currentSelectedName = ref('华语')
const playlists = ref([] as any[])
const playlistTags = ['华语', '流行', '摇滚', '民谣', '电子', '轻音乐', '说唱', '影视原声', 'ACG']
const pageInfo = ref({
  currentPage: 0,
  pageSize: 30,
})
const hasMore = ref(true)
const playlistContainer = ref<HTMLElement | null>(null)

function changeCategory(tag: string) {
  currentSelectedName.value = tag
  resetAndLoad()
}

function resetAndLoad() {
  pageInfo.value.currentPage = 0
  playlists.value = []
  hasMore.value = true
  getPlaylists(true)
}

async function getPlaylists(isReset = false) {
  if (loadingMore.value || (!hasMore.value && !isReset)) return

  if (isReset) {
    loading.value = true
  } else {
    loadingMore.value = true
  }

  try {
    const res: any = await sysDiscoveryPlaylistsApi({
      cat: currentSelectedName.value,
      offset: pageInfo.value.currentPage * pageInfo.value.pageSize,
      limit: pageInfo.value.pageSize,
    })
    const list = res.playlists || []
    playlists.value = isReset ? list : [...playlists.value, ...list]
    hasMore.value = !!res.more && list.length === pageInfo.value.pageSize
    pageInfo.value.currentPage++
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

const handleScroll = debounce(() => {
  const container = playlistContainer.value
  if (!container || loadingMore.value) return

  const { scrollTop, scrollHeight, clientHeight } = container
  if (scrollHeight - scrollTop - clientHeight < 120 && hasMore.value) {
    getPlaylists()
  }
}, 500)

onMounted(() => {
  getPlaylists(true)
})
</script>

<style lang="less">
.discoveryPlaylist {
  height: calc(100vh - 120px);
  width: 100%;
  overflow-y: auto;
  padding: 0 0.5rem 5rem;

  &::-webkit-scrollbar {
    display: none;
  }

  .category {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 1rem;
  }

  .loading-more {
    text-align: center;
    padding: 1rem;
    color: #999;
    font-size: 0.9rem;
  }
}
</style>
