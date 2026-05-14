<template>
  <!-- 封装歌曲列表 -->
  <div class="songlist">
    <el-table :data="props.songlist" stripe style="width: 100%" @row-dblclick="playSong" :row-class-name="addIndex">
      <el-table-column type="index" width="50" />
      <!-- 下载标签 -->
      <el-table-column prop="id" label="下载" width="80">
        <template #default="scope">
          <el-icon :size="18" class="download" @click="downloadSong(scope.row.id, scope.row.name)">
            <Download />
          </el-icon>
        </template>
      </el-table-column>
      <el-table-column label="红心" width="90" align="center">
        <template #default="scope">
          <i
            :class="['iconfont', 'icon-shoucang', 'heartIcon', { liked: scope.row.liked }]"
            @click.stop="toggleLike(scope.row)"
          ></i>
        </template>
      </el-table-column>
      <!-- 歌曲标题 -->
      <el-table-column prop="name" label="音乐标题" min-width="140">
        <template #default="scope">
          <span class="clikable" @click="playSong(scope.row)">{{ scope.row.name }}</span>
        </template>
      </el-table-column>
      <!-- 歌曲歌手 -->
      <el-table-column prop="ar[0].name" label="歌手" min-width="120">
        <template #default="scope">
          <span v-for="(author, index) in scope.row.ar" :key="author.id">
            <span class="clikable" @click="toSingerDetails(author.id)">
              {{ author.name }}
            </span>
            <!-- 最后一个歌手后面不加分隔符 -->
            <span v-if="index != scope.row.ar.length - 1">/</span>
          </span>
        </template>
      </el-table-column>
      <!-- 对应专辑 -->
      <el-table-column prop="al.name" label="专辑" min-width="120">
        <template #default="scope">
          <span class="clikable" @click="toAlbumDetails(scope.row.al.id)">{{ scope.row.al.name }}</span>
        </template>
      </el-table-column>
      <!-- 歌曲时长 -->
      <el-table-column prop="dt" label="时长" min-width="60" align="center">
        <template #default="scope">
          <span>{{ msToMinSeconed(scope.row.dt) }}</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { usePlayerStore } from '@/stores/player'
import { msToMinSeconed } from '@/utils/time'
import { useRouter } from 'vue-router'
import { songDownLoadApi, sysSongUrlApi, sysToggleLikeSongApi } from '@/api/song'
import { ElMessage } from 'element-plus'
import { Download } from '@element-plus/icons-vue'

const router = useRouter()
const store = usePlayerStore()
const props = defineProps(['songlist'])
// 为 element-Plus 表格的行属性中添加索引
function addIndex({ row, rowIndex }: { row: any, rowIndex: number }) {
  //把每一行的索引放进row
  row.index = rowIndex
}

// 播放音乐
async function playSong(row: any) {
  // 如果歌单已经变了，就改变歌单
  if (props.songlist != store.playlist) {
    store.playlist = props.songlist
  }
  // 如果之前有正在播放的歌曲，则先将其执行暂停操作再进行后续步骤
  store.isPlaying = false
  store.index = row.index
  store.updateCurSong()
}

async function toggleLike(row: any) {
  if (!localStorage.getItem('token')) {
    ElMessage.warning('请先登录本系统账号')
    return
  }
  const res: any = await sysToggleLikeSongApi(row.id)
  row.liked = res.liked
  store.syncSongLiked(row.id, res.liked)
  ElMessage.success(res.liked ? '已加入我喜欢的音乐' : '已取消红心')
}

// 跳转歌手详情
function toSingerDetails(id: number | string) {
  if (typeof id === 'string') {
    ElMessage.info('本地歌手详情页后续接入')
    return
  }
  router.push({
    name: 'singerDetails',
    params: { id },
  })
}

// 跳转专辑详情
function toAlbumDetails(id: number | string) {
  if (!id || typeof id === 'string') {
    ElMessage.info('本地专辑详情页后续接入')
    return
  }
  router.push({
    name: 'albumDetails',
    params: { id },
  })
}

//下载歌曲
async function downloadSong(id: number | string, name: string) {
  try {
    // 调用 API 并提取 data 中的 url
    const row = props.songlist?.find((item: any) => item.id === id)
    const res = row?.source === 'system' ? await sysSongUrlApi(id) : await songDownLoadApi(id as number)
    if (res.data && typeof res.data.url === 'string') {
      const url = res.data.url;
      await saveSongFile(url, name)
    } else if (Array.isArray(res.data) && typeof res.data[0]?.url === 'string') {
      await saveSongFile(res.data[0].url, name)
    } else {
      ElMessage.error('你没有登录或者你不是VIP')
    }
  } catch (error) {
    ElMessage.error(`下载歌曲时发生错误:${error}`);
  }
}

async function saveSongFile(url: string, name: string) {
  const response = await fetch(url);
  const blob = await response.blob();
  const urlBlob = window.URL.createObjectURL(blob);

  const link = document.createElement('a');
  link.href = urlBlob;
  link.download = `${name}.mp3`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(urlBlob);
  ElMessage.success('下载成功')
}
</script>

<style lang="less">
.songlist {
  cursor: pointer;

  .el-table {
    font-size: 13px;
  }

  .download {
    &:hover {
      color: #ec4141;
      transform: scale(1.1);
    }
  }

  .heartIcon {
    font-size: 18px;
    color: #909399;
    transition: color 0.2s ease, transform 0.2s ease;

    &:hover {
      color: #ec4141;
      transform: scale(1.12);
    }

    &.liked {
      color: #ec4141;
    }
  }

  .clikable {

    &:hover {
      color: #ec4141;
      border-bottom: 1px solid #ec4141;
    }
  }
}
</style>
