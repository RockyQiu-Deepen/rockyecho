<template>
  <div class="systemMusic">
    <div class="toolbar">
      <div>
        <h2>本地音乐库</h2>
      </div>
      <el-input
        v-model="keyword"
        placeholder="搜索本地歌曲、歌手、专辑或流派"
        clearable
        @keyup.enter="loadSongs"
        @clear="loadSongs"
      >
        <template #append>
          <el-button @click="loadSongs">搜索</el-button>
        </template>
      </el-input>
    </div>

    <el-tabs v-model="activeTab" v-loading="isLoading">
      <el-tab-pane label="系统推荐" name="recommend">
        <CSonglist :songlist="recommendSongs" />
      </el-tab-pane>
      <el-tab-pane label="热门榜单" name="hot">
        <CSonglist :songlist="hotSongs" />
      </el-tab-pane>
      <el-tab-pane label="全部歌曲" name="all">
        <CSonglist :songlist="songs" />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { sysDailySongsApi, sysHotSongsApi, sysSongListApi } from '@/api/song'
import CSonglist from '@/components/common/CSonglist.vue'

const activeTab = ref('recommend')
const isLoading = ref(false)
const keyword = ref('')
const songs = ref<any[]>([])
const hotSongs = ref<any[]>([])
const recommendSongs = ref<any[]>([])

async function loadSongs() {
  isLoading.value = true
  const [allRes, hotRes, recommendRes]: any = await Promise.all([
    sysSongListApi({ keywords: keyword.value, limit: 50 }),
    sysHotSongsApi(),
    sysDailySongsApi().catch(() => ({ songs: [] })),
  ])
  songs.value = allRes.songs || allRes.result?.songs || []
  hotSongs.value = hotRes.songs || []
  recommendSongs.value = recommendRes.data?.dailySongs || recommendRes.songs || hotSongs.value
  isLoading.value = false
}

loadSongs()
</script>

<style lang="less" scoped>
.systemMusic {
  width: 100%;
  padding: 0 1rem 5rem;

  .toolbar {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 2rem;
    margin-bottom: 1rem;

    h2 {
      margin: 0 0 0.35rem;
      font-size: 24px;
      font-weight: 700;
      color: #111827;
    }

    .el-input {
      width: 360px;
      flex-shrink: 0;
    }
  }
}
</style>
