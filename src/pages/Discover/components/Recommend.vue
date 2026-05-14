<template>
  <div class="recommend" v-loading="isLoading">
    <section class="section">
      <div class="title">网易云歌曲</div>
      <CSonglist :songlist="songs" />
    </section>

    <section class="section">
      <div class="title">推荐歌单</div>
      <CPlaylist :playlists="playlists" />
    </section>

    <section class="section">
      <div class="title">热门歌曲</div>
      <CSonglist :songlist="hotSongs" />
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { sysDiscoveryHotSongsApi, sysDiscoveryPlaylistsApi, sysDiscoverySongsApi } from '@/api/discovery'
import CPlaylist from '@/components/common/CPlaylist.vue'
import CSonglist from '@/components/common/CSonglist.vue'

const isLoading = ref(true)
const songs = ref<any[]>([])
const hotSongs = ref<any[]>([])
const playlists = ref<any[]>([])

async function getData() {
  isLoading.value = true
  try {
    const [recommendRes, hotRes, playlistRes]: any = await Promise.all([
      sysDiscoverySongsApi({ limit: 30 }).catch(() => ({ songs: [] })),
      sysDiscoveryHotSongsApi({ limit: 20 }),
      sysDiscoveryPlaylistsApi({ limit: 18 }),
    ])
    songs.value = recommendRes.songs || []
    hotSongs.value = hotRes.songs || []
    playlists.value = playlistRes.playlists || []
  } finally {
    isLoading.value = false
  }
}

getData()
</script>

<style lang="less" scoped>
.recommend {
  padding: 0 1rem 5rem;

  .section {
    margin-bottom: 1.5rem;
  }

  .title {
    margin-bottom: 0.75rem;
    line-height: 24px;
    font-size: 22px;
    font-weight: 700;
    color: #111827;
  }
}
</style>
