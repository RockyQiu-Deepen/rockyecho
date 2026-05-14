<template>
  <!-- 歌曲控制 -->
  <div class="playerControl">
    <!-- 控制 -->
    <div class="control">
      <!-- 循环模式 -->
      <div class="cycleMode" @click="switchLoopMode">
        <i class="iconfont icon-xunhuanbofang" v-if="loopMode == 'loop'"></i>
        <i class="iconfont icon-suijibofang" v-if="loopMode == 'random'"></i>
        <i class="iconfont icon-danquxunhuan" v-if="loopMode == 'cycle'"></i>
      </div>
      <!-- 收藏 -->
      <div class="love" @click="toggleSystemLike">
        <i :class="['iconfont', 'icon-shoucang', { liked: store.curSongInfo.liked }]"></i>
      </div>
      <!-- 上一首 -->
      <div class="prev" @click="prevSong">
        <i class="iconfont icon-shangyishoushangyige"></i>
      </div>
      <!-- 播放/暂停 -->
      <div class="isPlay" id="isPlay" @click="togglePlay">
        <i v-if="!store.isPlaying" class="iconfont icon-bofang"></i>
        <i v-else class="iconfont icon-zanting"></i>
      </div>
      <!-- 下一首 -->
      <div class="next" @click="nextSong()">
        <i class="iconfont icon-xiayigexiayishou"></i>
      </div>
      <!-- 音量控制 -->
      <div class="volume">
        <!-- 是否静音 -->
        <div class="mute" @click="toggleMute">
          <i v-if="!isMute" class="iconfont icon-shengyin"></i>
          <i v-else class="iconfont icon-shengyinjingyin"></i>
        </div>
        <el-slider v-model="curVolume" @change="changeVolume" :show-tooltip="false" :max="100">
        </el-slider>
      </div>
    </div>
    <!-- 进度条 -->
    <div class="progressBar">
      <div class="curTime">{{ curTime }}</div>
      <el-slider v-model="store.curDuration" :max="duration" @change="changeDuration" :show-tooltip="false" />
      <div class="endTime">{{ endTime }}</div>
    </div>
    <!-- 播放音乐的核心组件 autoplay-->
    <audio
      ref="audioPlayer"
      :src="store.curSongUrl"
      @canplaythrough="handleCanPlayThrough"
      @timeupdate="timeupdate"
      @ended="handleEnded"
      :autoplay="store.isPlaying"
    ></audio>
  </div>
</template>


<script setup lang="ts">
import { usePlayerStore } from '@/stores/player'
import { sysRecordBehaviorApi, sysToggleLikeSongApi } from '@/api/song'
import { msToMinSeconed } from '@/utils/time'
import { ElMessage } from 'element-plus'
import { computed, ref, watch } from 'vue'


const store = usePlayerStore()

// 控制audio的Ref
const audioPlayer = ref()
// 循环模式 loop random cycle
const loopMode = ref('loop')
const completedSongId = ref<number | string | null>(null)
const startedSongId = ref<number | string | null>(null)


// 当前时间 字符串
const curTime = computed(() => {
  return msToMinSeconed(store.curDuration)
})
// 总时间 毫秒
const duration = computed(() => {
  return store.curSongInfo.dt || 0
})
// 总时间 字符串
const endTime = computed(() => {
  return msToMinSeconed(duration.value)
})



// 切换循环模式
function switchLoopMode() {
  if (loopMode.value == 'loop') {
    loopMode.value = 'random'
    ElMessage.success('切换为随机播放模式')
  } else if (loopMode.value == 'random') {
    loopMode.value = 'cycle'
    ElMessage.success('切换为单曲循环播放模式')
  } else {
    loopMode.value = 'loop'
    ElMessage.success('切换为顺序循环播放模式')
  }
}

// 播放/暂停
function togglePlay() {
  if (store.curSongUrl == '') {
    ElMessage.warning('当前无音乐播放')
    return
  }
  store.isPlaying = !store.isPlaying
  if (store.isPlaying) {
    audioPlayer.value.play()
  } else {
    audioPlayer.value.pause()
  }
}

// 拖动进度条
function changeDuration(val: number) {
  // 如果有播放音乐
  if (store.curSongUrl) {
    store.curDuration = val
    audioPlayer.value.currentTime = val / 1000
  } else {
    store.curDuration = 0
    ElMessage.warning('无可播放歌曲，无法进行操作')
  }
}

async function recordSystemBehavior(behavior_type: 'play' | 'complete' | 'skip' | 'like' | 'unlike') {
  if (!localStorage.getItem('token') || !store.isSystemSong(store.curSongInfo) || !store.curSongInfo.id) return
  await sysRecordBehaviorApi({
    song: store.curSongInfo.id,
    behavior_type,
    progress_ms: Math.floor(store.curDuration),
    duration_ms: store.curSongInfo.dt || 0,
  }).catch(() => {})
}

async function handleCanPlayThrough() {
  if (startedSongId.value === store.curSongInfo.id) return
  startedSongId.value = store.curSongInfo.id
  await recordSystemBehavior('play')
}

async function toggleSystemLike() {
  if (!store.curSongInfo.id) {
    ElMessage.warning('当前无音乐播放')
    return
  }
  if (!localStorage.getItem('token')) {
    ElMessage.warning('请先登录本系统账号')
    return
  }
  const res: any = await sysToggleLikeSongApi(store.curSongInfo.id)
  store.syncSongLiked(store.curSongInfo.id, res.liked)
  ElMessage.success(res.liked ? '已加入我喜欢的音乐' : '已取消红心')
}

// 上一首
function prevSong() {
  recordSystemBehavior('skip')
  // 顺序循环和单曲循环都是单位1
  if (loopMode.value == 'loop' || loopMode.value == 'cycle') {
    // 如果是第一首的上一首就是最后一首
    store.index = store.index == 0 ? store.playlist.length - 1 : store.index - 1
  } else if (loopMode.value == 'random') {
    store.index = Math.floor(Math.random() * store.playlist.value.length)
  }
  store.updateCurSong()
}

// 下一首
function nextSong(recordSkip = true) {
  if (recordSkip) recordSystemBehavior('skip')
  if (loopMode.value == 'loop' || loopMode.value == 'cycle') {
    // 如果是最后一首的下一首就是第一首
    store.index = store.index == store.playlist.length - 1 ? 0 : store.index + 1
  } else if (loopMode.value == 'random') {
    store.index = Math.floor(Math.random() * store.playlist.length)
  }
  store.updateCurSong()
}

// 监听切换歌曲
watch(
  () => store.curSongUrl, (val, oldVal) => {
    // 切换的歌曲，更新为0, 且默认播放
    if (val != oldVal) {
      store.curDuration = 0
      store.isPlaying = true
      completedSongId.value = null
      startedSongId.value = null
    }
  },
)

// 是否静音控制
const isMute = ref(false)
// 当前音量大小 默认100
const curVolume = ref(100)

//切换是否静音
function toggleMute() {
  isMute.value = !isMute.value
  if (isMute.value) {
    ElMessage.success('开启静音')
  } else {
    ElMessage.warning('关闭静音')
  }
}
// 拖动音量进度条
function changeVolume(val: number) {
  curVolume.value = val
  audioPlayer.value.volume = val / 100
}
// 监听是否是静音
watch(
  () => isMute.value, () => {
    if (isMute.value) {
      audioPlayer.value.volume = 0
    } else {
      audioPlayer.value.volume = curVolume.value / 100
    }
  }
)

// 播放音乐自动触发
function timeupdate(e: any) {
  // 更新歌曲的当前播放时长
  store.curDuration = e.target.currentTime * 1000

  // 判断歌曲是否为试听歌曲
  if (e.target.ended && curTime.value < endTime.value) {
    ElMessage.warning('VIP歌曲,试听结束！！！')
    // 暂停播放
    store.isPlaying = false
  }

  // 当歌曲播放完毕后，并根据歌曲的循环方式进行操作
  if (e.target.ended && curTime.value == endTime.value) {
    handleEnded(e)
  }
}

async function handleEnded(e: any) {
  if (completedSongId.value !== store.curSongInfo.id) {
    completedSongId.value = store.curSongInfo.id
    await recordSystemBehavior('complete')
  }
  store.isPlaying = false
  if (loopMode.value == 'cycle') {
    e.target.currentTime = 0
    store.curDuration = 0
  } else {
    nextSong(false)
  }
}

</script>

<style lang="less" scoped>
.playerControl {
  width: 60%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;

  .control {
    width: 60%;
    height: 60%;
    display: flex;
    align-items: center;
    justify-content: space-around;

    div {
      cursor: pointer;

      i {
        font-size: 20px;
      }
    }

    .love i {
      color: #909399;
      transition: color 0.2s ease, transform 0.2s ease;

      &.liked {
        color: #ec4141;
      }

      &:hover {
        color: #ec4141;
        transform: scale(1.12);
      }
    }

    #isPlay i {
      font-size: 34px;
    }

    .volume {
      display: flex;
      align-items: center;
      cursor: pointer;
      width: 6rem;

      i {
        font-size: 24px;
        margin-right: 1rem;
      }
    }
  }

  .progressBar {
    width: 90%;
    height: 40%;
    display: flex;
    align-items: center;

    .curTime,
    .endTime {
      font-size: 13px;
      margin: 0 10px;
      color: #888;
    }
  }
}
</style>
