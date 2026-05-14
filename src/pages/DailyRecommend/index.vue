<template>
  <div class="dailyRecommend">
    <!-- 顶部 -->
    <div class="top">
      <!-- 日历 -->
      <div class="calender">
        <i class="iconfont">&#xe89e;</i>
        <!-- 今天日期 -->
        <div class="date">{{ (new Date()).getDate() }}</div>
      </div>
      <div class="descrip">
        <p class="title">个性推荐</p>
      </div>
    </div>
    <!-- 选项卡 -->
    <el-tabs v-model="selectedTag" class="Content" v-loading="isLoading">
      <el-tab-pane label="每日推荐歌曲" name="dailySongs">
        <CSonglist :songlist="dailySongs" />
      </el-tab-pane>
      <el-tab-pane label="每日推荐歌单" name="dailyPlaylist">
        <CPlaylist :playlists="dailyPlaylist" :columns="4" />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref } from "vue"
import { sysDailyPlaylistsApi } from "@/api/discovery"
import { sysDailySongsApi } from "@/api/song"
import CSonglist from "../../components/common/CSonglist.vue"
import CPlaylist from '../../components/common/CPlaylist.vue'

const isLoading = ref(true)

const selectedTag = ref('dailySongs')

const dailySongs = ref()
const dailyPlaylist = ref()

// 获取每日推荐数据
async function getDailyData() {
  isLoading.value = true
  try {
    const [songs, dailyPlaylists]: any = await Promise.all([
      sysDailySongsApi(),
      sysDailyPlaylistsApi(),
    ])
    dailySongs.value = songs.data?.dailySongs || songs.songs || []
    dailyPlaylist.value = dailyPlaylists.playlists || []
  } catch (err) {
    console.warn("Personalized data failed", err);
  }
  isLoading.value = false
}

getDailyData()
</script>

<style lang="less" scoped>
.dailyRecommend {
  width: 100%;

  .top {
    display: flex;
    align-items: center;
    margin-bottom: 1rem;

    .calender {
      position: relative;
      color: rgb(238, 82, 82);
      padding: 0 1rem;

      i {
        font-size: 5rem;
      }

      .date {
        position: absolute;
        top: 65%;
        left: 50%;
        transform: translate(-50%, -50%);
        font-size: 28px;
        font-weight: 600;
      }
    }

    .descrip {
      .title {
        font-size: 20px;
        font-weight: 600;
      }

      .subtitle {
        display: none;
      }
    }
  }

  .Content {
    width: 100%;
    padding: 0 1rem;
  }
}
</style>
