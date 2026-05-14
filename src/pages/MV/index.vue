<template>
  <div class="mv">
    <div class="top">
      <div>
        <div class="title">歌曲 MV</div>
      </div>
      <el-button plain color="#ed5736" @click="reload">刷新</el-button>
    </div>

    <div class="category">
      <el-button
        v-for="item in categories"
        :key="item"
        :type="condition.cat === item ? 'danger' : 'default'"
        plain
        @click="switchCategory(item)"
      >
        {{ item }}
      </el-button>
    </div>

    <CVideoList :video-data="mvData" v-loading="isLoading" />

    <div class="continueLoading">
      <el-button color="#ed5736" plain :disabled="!condition.isMore" @click="continueLoading">
        {{ condition.isMore ? '点击查看更多' : '暂无更多 MV' }}
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { sysRecommendedMvApi } from '@/api/mv'
import CVideoList from '../../components/common/CMVList.vue'

const isLoading = ref(true)
const condition = reactive({
  cat: '华语',
  count: 1,
  limit: 24,
  isMore: false,
})
const mvData = ref<any[]>([])
const categories = ['华语', '流行', '摇滚', '民谣', '电子', '轻音乐', '说唱', '影视原声', 'ACG']

async function getMV() {
  isLoading.value = true
  try {
    const res: any = await sysRecommendedMvApi({
      cat: condition.cat,
      offset: (condition.count - 1) * condition.limit,
      limit: condition.limit,
    })
    const videos = res.videos || []
    mvData.value = condition.count === 1 ? videos : [...mvData.value, ...videos]
    condition.isMore = !!res.hasMore
  } finally {
    isLoading.value = false
  }
}

function reload() {
  condition.count = 1
  mvData.value = []
  getMV()
}

function switchCategory(cat: string) {
  condition.cat = cat
  reload()
}

function continueLoading() {
  if (!condition.isMore) return
  condition.count++
  getMV()
}

getMV()
</script>

<style lang="less" scoped>
.mv {
  .top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 1rem 0 1.25rem;

    .title {
      font-size: 24px;
      font-weight: 700;
      color: #111827;
    }

  }

  .category {
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    margin-bottom: 1.25rem;

    :deep(.el-button) {
      min-width: 106px;
      height: 58px;
      margin-left: 0;
      font-size: 18px;
      font-weight: 700;
      border-radius: 8px;
    }
  }

  .continueLoading {
    display: flex;
    justify-content: center;
    padding: 1rem;
  }
}
</style>
