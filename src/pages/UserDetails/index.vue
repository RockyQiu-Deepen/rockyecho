<template>
  <div class="userDetails">
    <!-- ================= 网易云系统原版展示 ================= -->
    <div v-if="!isSysUser" class="userInfo" v-loading="isLoading">
      <div class="img">
        <img :src="userInfo.avatarUrl" alt="" />
      </div>
      <div class="text">
        <!-- 基本信息 -->
        <div class="basic">
          <div class="nickname">{{ userInfo.nickname }}</div>
          <div class="level">Lv.{{ userInfo.level }}</div>
        </div>
        <el-divider />
        <!-- 用户数据 -->
        <div class="userData">
          <div class="message clikable">
            <div class="count">{{ userInfo.eventCount }}</div>
            <div class="tag">动态</div>
          </div>
          <div class="attention clikable" @click="toFollows">
            <div class="count">{{ userInfo.follows }}</div>
            <div class="tag">关注</div>
          </div>
          <div class="fans clikable" @click="toFolloweds">
            <div class="count">{{ userInfo.followeds }}</div>
            <div class="tag">粉丝</div>
          </div>
        </div>
        <!-- 用户 id -->
        <div class="uid">
          用户ID：<span>{{ userInfo.userId }}</span>
        </div>
        <!-- 用户个人介绍 -->
        <div class="description">
          个人介绍：<span>{{ userInfo.signature }} </span>
          <span v-if="!userInfo.signature">暂无个人介绍</span>
        </div>
      </div>
    </div>
    
    <div class="createPlaylist" v-if="!isSysUser && createdPlaylist.length">
      <div class="title">
        {{ userInfo.nickname }}创建的歌单({{ createdPlaylist.length }})
      </div>
      <CPlaylist :playlists="createdPlaylist" />
    </div>
    <div class="subscribedPlaylist" v-if="!isSysUser && subscribedPlaylist.length">
      <div class="title">
        {{ userInfo.nickname }}收藏的歌单({{ subscribedPlaylist.length }})
      </div>
      <CPlaylist :playlists="subscribedPlaylist" />
    </div>

    <!-- ================= 本地系统专属优化版展示 ================= -->
    <div v-if="isSysUser" class="userInfo sysUserInfo" v-loading="isLoading">
      <div class="img">
        <img :src="userInfo.avatarUrl || 'https://cube.elemecdn.com/3/7c/3ea6beec64369c2642b92c6726f1epng.png'" alt="" />
      </div>
      <div class="text">
        <div class="basic">
          <div class="nickname">{{ userInfo.nickname }}</div>
          <div class="level">Lv.{{ userInfo.level || 9 }}</div>
          <el-button v-if="isMe" size="small" type="primary" plain @click="openEditProfile" style="margin-left: 1rem">编辑资料</el-button>
        </div>
        <el-divider />
        <div class="userData">
          <div class="message clikable">
            <div class="count">{{ userInfo.eventCount || 0 }}</div>
            <div class="tag">动态</div>
          </div>
          <div class="attention clikable" @click="toFollows">
            <div class="count">{{ userInfo.follows || 0 }}</div>
            <div class="tag">关注</div>
          </div>
          <div class="fans clikable" @click="toFolloweds">
            <div class="count">{{ userInfo.followeds || 0 }}</div>
            <div class="tag">粉丝</div>
          </div>
        </div>
        <div class="description">
          个人介绍：<span>{{ userInfo.signature || '暂无个人介绍，前方是未知，迎面是海风' }} </span>
        </div>
      </div>
    </div>
    
    <div class="createPlaylist" v-if="isSysUser && (createdPlaylist.length || isMe)">
      <div class="title" style="display: flex; align-items: center;">
        {{ isMe ? '我创建的歌单' : userInfo.nickname + '创建的歌单' }}({{ createdPlaylist.length }})
        <el-button v-if="isMe" size="small" circle icon="Plus" @click="isCreatePlaylistDialogVisible = true" style="margin-left: 1rem;" title="创建新歌单"></el-button>
      </div>
      <CPlaylist v-if="createdPlaylist.length" :playlists="createdPlaylist" :editable="isMe" @edit="openEditPlaylist" />
      <div v-else-if="isMe" style="padding: 2rem; text-align: center; color: #999;">
        暂无歌单，点击上方按钮创建一个吧
      </div>
    </div>
    <div class="subscribedPlaylist" v-if="isSysUser && subscribedPlaylist.length">
      <div class="title">
        {{ userInfo.nickname }}收藏的系统歌单({{ subscribedPlaylist.length }})
      </div>
      <CPlaylist :playlists="subscribedPlaylist" />
    </div>
    <div class="recommendPlaylist" v-if="isSysUser && isMe && recommendedPlaylist.length">
      <div class="title">
        最近听歌歌单
      </div>
      <CPlaylist :playlists="recommendedPlaylist" />
    </div>

    <!-- ================= 弹窗组件 (仅系统用户有效) ================= -->
    <el-dialog v-model="isEditProfileDialogVisible" title="修改个人资料" width="400px" append-to-body>
      <el-form :model="profileForm" label-width="80px">
        <el-form-item label="昵称">
          <el-input v-model="profileForm.nickname" />
        </el-form-item>
        <el-form-item label="个人介绍">
          <el-input v-model="profileForm.signature" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="上传头像">
          <el-upload
            class="avatar-uploader"
            action="/sys-api/users/avatar/upload/"
            :headers="uploadHeaders"
            :show-file-list="false"
            :on-success="handleAvatarSuccess"
            accept="image/*"
          >
            <img v-if="profileForm.avatarUrl" :src="profileForm.avatarUrl" class="upload-avatar-img" />
            <el-icon v-else class="avatar-uploader-icon"><Plus /></el-icon>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="isEditProfileDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitProfileUpdate">保存修改</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="isCreatePlaylistDialogVisible" title="新建系统歌单" width="460px" append-to-body>
      <el-form :model="playlistForm" label-width="78px">
        <el-form-item label="歌单名">
          <el-input v-model="playlistForm.name" placeholder="为新歌单起个名字吧..." />
        </el-form-item>
        <el-form-item label="简介">
          <el-input v-model="playlistForm.description" type="textarea" :rows="3" placeholder="写一点这张歌单的心情或主题" />
        </el-form-item>
        <el-form-item label="封面">
          <div class="playlist-cover-editor">
            <el-upload
              class="playlist-cover-uploader"
              action="/sys-api/music/playlists/cover/upload/"
              :headers="uploadHeaders"
              :show-file-list="false"
              :on-success="handleCreateCoverSuccess"
              accept="image/*"
            >
              <img v-if="playlistForm.coverImgUrl" :src="playlistForm.coverImgUrl" class="playlist-cover-img" />
              <el-icon v-else class="playlist-cover-icon"><Plus /></el-icon>
            </el-upload>
            <el-input v-model="playlistForm.coverImgUrl" placeholder="也可以粘贴图片 URL；留空则默认取第一首歌封面" />
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="closeCreatePlaylistDialog">取消</el-button>
        <el-button type="primary" @click="submitCreatePlaylist">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="isEditPlaylistDialogVisible" title="编辑歌单" width="460px" append-to-body>
      <el-form :model="editPlaylistForm" label-width="78px">
        <el-form-item label="歌单名">
          <el-input v-model="editPlaylistForm.name" placeholder="歌单名称" />
        </el-form-item>
        <el-form-item label="简介">
          <el-input v-model="editPlaylistForm.description" type="textarea" :rows="3" placeholder="设置歌单简介" />
        </el-form-item>
        <el-form-item label="封面">
          <div class="playlist-cover-editor">
            <el-upload
              class="playlist-cover-uploader"
              action="/sys-api/music/playlists/cover/upload/"
              :headers="uploadHeaders"
              :show-file-list="false"
              :on-success="handleEditCoverSuccess"
              accept="image/*"
            >
              <img v-if="editPlaylistForm.coverImgUrl" :src="editPlaylistForm.coverImgUrl" class="playlist-cover-img" />
              <el-icon v-else class="playlist-cover-icon"><Plus /></el-icon>
            </el-upload>
            <div class="cover-inputs">
              <el-input v-model="editPlaylistForm.coverImgUrl" placeholder="粘贴图片 URL；清空后默认取第一首歌封面" />
              <el-button plain @click="editPlaylistForm.coverImgUrl = ''">使用默认封面</el-button>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="isEditPlaylistDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitEditPlaylist">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router'
import { userDetailsApi, userPlaylistApi, sysProfileUpdateApi, sysCreatePlaylistApi, sysUserPlaylistApi, sysFavoritePlaylistsApi, sysUpdatePlaylistApi } from '@/api/user'
import { sysPersonalizedPlaylistsApi } from '@/api/discovery'
import { getSysAccountInfoApi } from '@/api/login'
import CPlaylist from '@/components/common/CPlaylist.vue'
import { useUserStore } from '@/stores/user'
import { Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const id = computed(() => {
  return route.params.id || userStore.uid
})

const isSysUser = computed(() => {
  return !!localStorage.getItem('token')
})

const isMe = computed(() => {
  return !route.params.id || String(route.params.id) === String(userStore.uid)
})

const isLoading = ref(true)

const userInfo = ref<any>({
  avatarUrl: '',
  nickname: '',
  signature: ''
})
const createdPlaylist = ref<any>([])
const subscribedPlaylist = ref<any>([])
const recommendedPlaylist = ref<any[]>([])

const isEditProfileDialogVisible = ref(false)
const profileForm = ref({ nickname: '', avatarUrl: '', signature: '' })

const isCreatePlaylistDialogVisible = ref(false)
const playlistForm = ref({ name: '', description: '', coverImgUrl: '' })
const isEditPlaylistDialogVisible = ref(false)
const editPlaylistForm = ref({ id: '', name: '', description: '', coverImgUrl: '' })

const uploadHeaders = computed(() => {
  return {
    Authorization: `Bearer ${localStorage.getItem('token')}`
  }
})

function handleAvatarSuccess(res: any) {
  if (res.code === 200) {
    profileForm.value.avatarUrl = res.url
    ElMessage.success('上传并解析头像成功')
  } else {
    ElMessage.error(res.error || '头像上传失败')
  }
}

function handleCreateCoverSuccess(res: any) {
  if (res.code === 200) {
    playlistForm.value.coverImgUrl = res.url
    ElMessage.success('歌单封面上传成功')
  } else {
    ElMessage.error(res.message || '歌单封面上传失败')
  }
}

function handleEditCoverSuccess(res: any) {
  if (res.code === 200) {
    editPlaylistForm.value.coverImgUrl = res.url
    ElMessage.success('歌单封面上传成功')
  } else {
    ElMessage.error(res.message || '歌单封面上传失败')
  }
}

function openEditProfile() {
  profileForm.value.nickname = userInfo.value.nickname || ''
  profileForm.value.avatarUrl = userInfo.value.avatarUrl || ''
  profileForm.value.signature = userInfo.value.signature || ''
  isEditProfileDialogVisible.value = true
}

async function submitProfileUpdate() {
  await sysProfileUpdateApi({
    nickname: profileForm.value.nickname,
    avatar: profileForm.value.avatarUrl,
    description: profileForm.value.signature
  })
  ElMessage.success('更新成功')
  isEditProfileDialogVisible.value = false
  getUserDetails()
  userStore.getUserData()
}

async function submitCreatePlaylist() {
  if (!playlistForm.value.name.trim()) {
    ElMessage.warning('歌单名不能为空')
    return
  }
  await sysCreatePlaylistApi({
    name: playlistForm.value.name.trim(),
    description: playlistForm.value.description,
    coverImgUrl: playlistForm.value.coverImgUrl,
  })
  ElMessage.success('创建成功')
  closeCreatePlaylistDialog()
  getUserDetails()
  userStore.getUserData()
}

function closeCreatePlaylistDialog() {
  isCreatePlaylistDialogVisible.value = false
  playlistForm.value = { name: '', description: '', coverImgUrl: '' }
}

function openEditPlaylist(item: any) {
  editPlaylistForm.value = {
    id: item.id,
    name: item.name || '',
    description: item.description || '',
    coverImgUrl: item.coverImgUrl || item.picUrl || '',
  }
  isEditPlaylistDialogVisible.value = true
}

async function submitEditPlaylist() {
  if (!editPlaylistForm.value.name.trim()) {
    ElMessage.warning('歌单名不能为空')
    return
  }
  await sysUpdatePlaylistApi(editPlaylistForm.value.id, {
    name: editPlaylistForm.value.name.trim(),
    description: editPlaylistForm.value.description,
    coverImgUrl: editPlaylistForm.value.coverImgUrl,
  })
  ElMessage.success('歌单已更新')
  isEditPlaylistDialogVisible.value = false
  getUserDetails()
  userStore.getUserData()
}

async function getUserDetails() {
  isLoading.value = true
  recommendedPlaylist.value = []
  if (isSysUser.value) {
    // 系统用户逻辑
    const info: any = await getSysAccountInfoApi()
    if (info && info.profile) {
      userInfo.value = info.profile
      userInfo.value.level = info.level
    }
    const [res, favoriteRes, recommendRes]: any = await Promise.all([
      sysUserPlaylistApi(id.value as string),
      isMe.value ? sysFavoritePlaylistsApi().catch(() => ({ playlist: [] })) : Promise.resolve({ playlist: [] }),
      isMe.value ? sysPersonalizedPlaylistsApi().catch(() => ({ playlists: [] })) : Promise.resolve({ playlists: [] }),
    ])
    createdPlaylist.value = []
    subscribedPlaylist.value = []
    recommendedPlaylist.value = (recommendRes?.playlists || []).map((item: any) => ({
      ...item,
      picUrl: item.picUrl || item.coverImgUrl,
    }))
    const playlist = [...(res?.playlist || []), ...(favoriteRes?.playlist || [])]
    if (playlist.length) {
      playlist.forEach((item: any) => {
        item.picUrl = item.coverImgUrl
        if (!item.subscribed) createdPlaylist.value.push(item)
        else subscribedPlaylist.value.push(item)
      })
    }
  } else {
    // 网易云原生逻辑
    const info: any = await userDetailsApi(id.value)
    userInfo.value = info.profile
    userInfo.value.level = info.level
    const res: any = await userPlaylistApi(id.value)
    createdPlaylist.value = []
    subscribedPlaylist.value = []
    if (res && res.playlist) {
      res.playlist.forEach((item: any) => {
        item.picUrl = item.coverImgUrl
        if (!item.subscribed) createdPlaylist.value.push(item)
        else subscribedPlaylist.value.push(item)
      })
    }
  }
  isLoading.value = false
}

function toFollows() {
  if (isSysUser.value) {
    ElMessage.info('暂无本地关注数据')
    return
  }
  router.push({
    name: 'follows',
    params: { id: id.value }
  })
}

function toFolloweds() {
  if (isSysUser.value) {
    ElMessage.info('暂无本地粉丝数据')
    return
  }
  router.push({
    name: 'followeds',
    params: { id: id.value }
  })
}

getUserDetails()
</script>

<style lang="less">
.userDetails {
  .userInfo {
    display: flex;
    padding: 0 1rem;
    width: 100%;
    margin-bottom: 2rem;

    .img {
      width: 12rem;
      height: 12rem;
      border-radius: 50%;
      overflow: hidden;
      flex-shrink: 0;

      img {
        width: 100%;
        height: 100%;
        object-fit: cover;
      }
    }

    .text {
      margin-left: 2rem;
      width: 100%;

      .basic {
        display: flex;
        align-items: center;
        padding-left: 1rem;

        .nickname {
          font-size: 24px;
          font-weight: 600;
          margin-right: 1rem;
        }

        .level {
          font-size: 13px;
          width: 2.2rem;
          height: 1.2rem;
          line-height: 1.2rem;
          border-radius: 10px;
          text-align: center;
          background-color: #ccc;
        }
      }

      .userData {
        display: flex;
        margin-bottom: 1rem;

        .clikable {
          &:hover {
            color: #ec4141;
            transform: scale(1.05);
          }
        }

        &>div {
          border-right: 1px solid #ddd;
          text-align: center;
          padding: 0 2rem;
          cursor: pointer;

          .count {
            font-size: 18px;
          }

          .tag {
            font-size: 12px;
          }
        }
      }

      .uid,
      .description {
        padding-left: 0.5rem;
        font-size: 13px;
        margin-bottom: 0.5rem;

        span {
          color: #444;
        }
      }
    }
  }

  .sysUserInfo {
    .img img {
      object-fit: cover;
      border-radius: 50%;
    }
  }

  .createPlaylist,
  .subscribedPlaylist,
  .recommendPlaylist {
    margin-bottom: 1rem;

    .title {
      font-size: 18px;
      font-weight: 600;
      margin-left: 0.5rem;
      padding: 0.5rem;
    }
  }

  /* 上传头像样式 */
  .avatar-uploader .el-upload {
    border: 1px dashed var(--el-border-color);
    border-radius: 6px;
    cursor: pointer;
    position: relative;
    overflow: hidden;
    transition: var(--el-transition-duration-fast);
  }

  .avatar-uploader .el-upload:hover {
    border-color: var(--el-color-primary);
  }

  .el-icon.avatar-uploader-icon {
    font-size: 28px;
    color: #8c939d;
    width: 100px;
    height: 100px;
    text-align: center;
  }

  .upload-avatar-img {
    width: 100px;
    height: 100px;
    display: block;
    object-fit: cover;
  }

  .playlist-cover-editor {
    width: 100%;
    display: flex;
    gap: 12px;
    align-items: center;

    .cover-inputs {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
  }

  .playlist-cover-uploader .el-upload {
    width: 96px;
    height: 96px;
    border: 1px dashed var(--el-border-color);
    border-radius: 8px;
    cursor: pointer;
    overflow: hidden;
  }

  .playlist-cover-img {
    width: 96px;
    height: 96px;
    display: block;
    object-fit: cover;
  }

  .playlist-cover-icon {
    width: 96px;
    height: 96px;
    font-size: 28px;
    color: #8c939d;
  }
}
</style>
