<template>
  <!-- 歌曲详情页 -->
  <div class="playDetails">
    <div class="details">
      <!-- 收起抽屉 -->
      <el-icon class="packUp" @click="store.showSongDetails = false">
        <ArrowDownBold />
      </el-icon>
      <!-- 歌曲信息和图片 -->
      <div class="left">
        <!-- 歌曲图片 -->
        <div class="songImage">
          <img :src="store.curSongInfo.al?.picUrl || ''" alt="歌曲封面" />
        </div>
        <!-- 歌曲信息 -->
        <div class="songInfo">
          <p class="name">{{ store.curSongInfo.name }}</p>
          <div class="author">
            <p v-for="ar in store.curSongInfo.ar" :key="ar.id">{{ ar.name }}</p>
          </div>
          <p class="album">{{ store.curSongInfo.al?.name || '' }}</p>
        </div>
      </div>
      <!-- 歌词部分 -->
      <div class="right">
        <div class="lyric" ref="lyric">
          <p
            v-for="(item, index) in store.lyric"
            :key="index"
            :class="{ active: store.curDuration >= item.time && store.curDuration <= item.next }"
          >
            {{ item.lrc }}
          </p>
        </div>
      </div>
    </div>
    <div class="similarSongs" v-if="similarSongs.length">
      <div class="sectionTitle">相似歌曲</div>
      <CSonglist :songlist="similarSongs" />
    </div>
    <!-- 歌曲评论 -->
    <div class="comment" v-show="store.curSongInfo.id && !store.isSystemSong(store.curSongInfo)">
      <CComments :type="'song'" :id="store.curSongInfo.id" :key="store.curSongInfo.id" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { usePlayerStore } from '@/stores/player.ts'
import { onMounted, onUnmounted, ref, watch } from 'vue'
import CComments from '@/components/common/CComments.vue'
import CSonglist from '@/components/common/CSonglist.vue'
import { sysSimilarSongsApi } from '@/api/song'
import { ArrowDownBold } from '@element-plus/icons-vue'

const store = usePlayerStore()
const similarSongs = ref<any[]>([])

// 歌词
const lyric = ref()

let timer: number | undefined = undefined

// 歌词滚动逻辑
onMounted(() => {
  // 歌词滚动1s刷新一次
  timer = setInterval(() => {
    // 获取播放到的歌词元素
    const p: any = document.querySelector('p.active')
    if (p && p.offsetTop > 300) {
      // 改变父元素的顶部位置
      lyric.value.scrollTop = p.offsetTop - 300
    }
  }, 1000)
})

// 销毁前破坏定时器
onUnmounted(() => {
  clearInterval(timer)
})

watch(
  () => store.curSongInfo.id,
  async () => {
    similarSongs.value = []
    if (!store.isSystemSong(store.curSongInfo) || !store.curSongInfo.id) return
    const res: any = await sysSimilarSongsApi(store.curSongInfo.id).catch(() => ({ songs: [] }))
    similarSongs.value = res.songs || []
  },
  { immediate: true },
)
</script>

<style lang="less">
.playDetails {
  height: 100%;
  width: 100%;
  background-image: linear-gradient(
    to bottom,
    #ec4141 0%,
    rgb(242, 199, 199) 20%,
    #eee 80%,
    #fff 100%
  );

  .details {
    width: 100%;
    height: 600px;
    display: flex;

    .el-icon {
      position: absolute;
      cursor: pointer;
      top: 1rem;
      left: 2rem;
      font-size: 24px;
      z-index: 1;
    }

    .left {
      width: 40%;
      height: 500px;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding-top: 3rem;

      .songImage {
        width: 280px;
        height: 280px;
        margin-bottom: 2rem;

        img {
          width: 100%;
          height: 100%;
          object-fit: cover;
          border-radius: 16px;
        }
      }

      .songInfo {
        width: 100%;
        text-align: center;
        padding: 0 2rem;

        .name {
          font-weight: 600;
          font-size: 24px;
          margin-bottom: 0.8rem;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }

        .author {
          display: flex;
          justify-content: center;
          flex-wrap: wrap;
          gap: 10px;
          margin-bottom: 0.8rem;

          p {
            font-size: 16px;
            color: #666;
          }
        }

        .album {
          font-size: 14px;
          color: #999;
        }
      }
    }

    .right {
      width: 60%;
      height: 500px;
      padding: 3rem 2rem 0 0;

      .lyric {
        width: 100%;
        height: 450px;
        padding: 1rem 0;
        text-align: center;
        overflow-y: auto;

        p {
          margin-bottom: 1.5rem;
          font-size: 16px;
          line-height: 1.6;
          transition: all 0.3s ease;
        }

        .active {
          color: #ec4141;
          font-size: 18px;
          font-weight: 500;
        }
      }
    }
  }

  .comment {
    padding: 0 1.5rem;
  }

  .similarSongs {
    padding: 0 1.5rem 1rem;

    .sectionTitle {
      font-size: 18px;
      font-weight: 600;
      margin-bottom: 0.5rem;
    }
  }
}
</style>
