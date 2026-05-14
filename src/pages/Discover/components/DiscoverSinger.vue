<template>
  <div class="singer">
    <div class="searchBar">
      <el-input v-model="keyword" placeholder="搜索歌手" clearable @keyup.enter="resetAndLoad" @clear="resetAndLoad">
        <template #append>
          <el-button @click="resetAndLoad">搜索</el-button>
        </template>
      </el-input>
    </div>

    <div class="category">
      <div class="opts">
        <el-button
          v-for="item in category.area"
          :key="item.key"
          :type="condition.areaKey === item.key ? 'danger' : 'default'"
          plain
          @click="switchOpt(item.key, 'area')"
        >
          {{ item.name }}
        </el-button>
      </div>
      <div class="opts">
        <el-button
          v-for="item in category.type"
          :key="item.key"
          :type="condition.typeKey === item.key ? 'danger' : 'default'"
          plain
          @click="switchOpt(item.key, 'type')"
        >
          {{ item.name }}
        </el-button>
      </div>
      <div class="opts initialOpts">
        <el-button
          v-for="item in category.initial"
          :key="item.key"
          :type="condition.initialKey === item.key ? 'danger' : 'default'"
          plain
          @click="switchOpt(item.key, 'initial')"
        >
          {{ item.name }}
        </el-button>
      </div>
    </div>

    <CSingerList :singerlist="singerlist" v-loading="isLoading" />
    <div class="continueLoading">
      <el-button color="#ed5736" plain :disabled="!condition.isMore" @click="continueLoading">
        {{ condition.isMore ? '点击查看更多' : '暂无更多歌手' }}
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { sysArtistListApi } from '@/api/discovery'
import { staticSingerCategory } from '../static/useStaticData'
import CSingerList from '@/components/common/CSingerList.vue'

const category = staticSingerCategory
const isLoading = ref(true)
const keyword = ref('')
const singerlist = ref<any[]>([])
const condition = reactive({
  areaKey: -1,
  typeKey: -1,
  initialKey: '-1',
  count: 1,
  limit: 30,
  isMore: false,
})

async function getSingerlist() {
  isLoading.value = true
  try {
    const res: any = await sysArtistListApi({
      keywords: keyword.value,
      area: condition.areaKey,
      type: condition.typeKey,
      initial: condition.initialKey,
      offset: (condition.count - 1) * condition.limit,
      limit: condition.limit,
    })
    const artists = (res.artists || []).map((artist: any) => ({
      ...artist,
      picUrl: artist.picUrl || artist.avatar || '/logo.svg',
      source: artist.source || 'netease',
    }))
    singerlist.value = condition.count === 1 ? artists : [...singerlist.value, ...artists]
    condition.isMore = !!res.more
  } finally {
    isLoading.value = false
  }
}

function resetAndLoad() {
  condition.count = 1
  singerlist.value = []
  getSingerlist()
}

function switchOpt(key: any, opt: string) {
  if (opt === 'area') condition.areaKey = key
  else if (opt === 'type') condition.typeKey = key
  else condition.initialKey = key
  resetAndLoad()
}

function continueLoading() {
  if (!condition.isMore) return
  condition.count++
  getSingerlist()
}

getSingerlist()
</script>

<style lang="less" scoped>
.singer {
  padding: 0 0.5rem 5rem;

  .searchBar {
    width: 360px;
    margin-bottom: 1rem;
  }

  .category {
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-bottom: 1rem;

    .opts {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .initialOpts {
      max-height: 92px;
      overflow: hidden;
    }
  }

  .continueLoading {
    display: flex;
    justify-content: center;
    padding: 1rem;
  }
}
</style>
