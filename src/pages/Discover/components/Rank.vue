<template>
  <div class="rank" v-loading="loading">
    <section v-if="systemToplist.length" class="section">
      <div class="title">系统Top歌单</div>
      <div class="toplistGrid">
        <div
          v-for="(item, index) in systemToplist"
          :key="item.id"
          class="toplistItem"
          @click="toPlaylistDetails(item)"
        >
          <el-image :src="item.coverImgUrl || item.picUrl" class="cover" fit="cover" />
          <div class="meta">
            <strong>{{ item.name }}</strong>
            <span class="heat">热度指数 {{ heatFlames(item, index) }}</span>
          </div>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="title">精选热度榜</div>
      <div class="toplistGrid">
        <div
          v-for="(item, index) in selectedToplist"
          :key="item.id"
          class="toplistItem"
          @click="toPlaylistDetails(item)"
        >
          <el-image :src="item.coverImgUrl || item.picUrl" class="cover" fit="cover" />
          <div class="meta">
            <strong>{{ item.name }}</strong>
            <span class="heat">热度指数 {{ heatFlames(item, index) }}</span>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { sysDiscoveryToplistsApi } from '@/api/discovery'

const router = useRouter()
const loading = ref(true)
const systemToplist = ref<any[]>([])
const selectedToplist = ref<any[]>([])
const targetToplistNames = [
  '电音榜',
  '音乐合伙人推荐榜',
  '日语榜',
  '韩语榜',
  '欧美热歌榜',
  '民谣榜',
  '国风榜',
  '网络热歌榜',
  '实时热度榜',
]

async function getToplist() {
  loading.value = true
  try {
    const res: any = await sysDiscoveryToplistsApi()
    const list = res.toplists || []
    systemToplist.value = list.slice(0, 4)
    selectedToplist.value = targetToplistNames
      .map((name) => list.find((item: any) => item.name === name || item.name?.includes(name)))
      .filter(Boolean)
  } finally {
    loading.value = false
  }
}

function toPlaylistDetails(item: any) {
  router.push({
    name: 'playlistDetails',
    params: { id: item.externalId || item.id },
  })
}

function heatFlames(item: any, index: number) {
  const count = Number(item.playCount || 0)
  if (count > 5000000000 || index < 2) return '🔥🔥🔥🔥🔥'
  if (count > 1000000000 || index < 5) return '🔥🔥🔥🔥'
  return '🔥🔥🔥'
}

getToplist()
</script>

<style lang="less" scoped>
.rank {
  padding: 0 1rem 5rem;

  .section {
    margin-bottom: 1.5rem;
  }

  .title {
    display: flex;
    justify-content: center;
    margin-bottom: 1rem;
    line-height: 24px;
    font-size: 22px;
    font-weight: 700;
    color: #111827;
  }

  .toplistGrid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 20px;
  }

  .toplistItem {
    height: 220px;
    display: flex;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    overflow: hidden;
    background: #fff;
    cursor: pointer;
    transition: transform 0.2s ease, border-color 0.2s ease;

    &:hover {
      transform: translateY(-2px);
      border-color: rgba(236, 65, 65, 0.35);
    }

    .cover {
      width: 220px;
      height: 220px;
      flex-shrink: 0;
    }

    .meta {
      min-width: 0;
      padding: 28px 22px;

      strong {
        display: block;
        font-size: 24px;
        color: #111827;
        margin-bottom: 16px;
      }

      .heat {
        color: #ec4141;
        font-weight: 700;
        font-size: 16px;
      }
    }
  }
}
</style>
