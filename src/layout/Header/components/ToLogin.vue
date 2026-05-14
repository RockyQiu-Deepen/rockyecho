<template>
  <div class="toLogin">
    <!-- 未登录时展示 -->
    <div v-if="!isLogin" class="clickLogin">
      <span @click="loginDialogIsVisible = true">点击登录</span>
    </div>
    <!-- 登录时展示 -->
    <div v-if="isLogin" class="userInfo" @click="toUserDetails">
      <!-- 用户头像 -->
      <img :src="displayAvatar" alt="" />
      <!-- 用户名称 -->
      <span>{{ displayNickname }}</span>
      <!-- 退出登录 -->
      <div class="quit" v-if="isLogin">
        <el-button :icon="SwitchButton" circle size="large" @click.stop="quitDialogIsVisible = true" />
      </div>
    </div>
    <!-- 登录页面弹窗 -->
    <el-dialog
      v-model="loginDialogIsVisible"
      width="30%"
      :modal="false"
      :center="true"
      :draggable="true"
      top="10vh"
      @close="closeDialog"
    >
      <Login :loginDialogIsVisible="loginDialogIsVisible" :closeDialog="closeDialog" ref="loginRef"></Login>
    </el-dialog>
  </div>

  <!-- 退出登录弹窗 -->
  <el-dialog v-model="quitDialogIsVisible" title="退出登录" width="250px" :center="true" :modal="false" :draggable="true">
    <span class="quitHint">请问是否确认退出登录</span>
    <template #footer>
      <span class="dialog-footer">
        <el-button type="danger" @click="toLogout">确定</el-button>
        <el-button @click="quitDialogIsVisible = false">取消</el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script lang="ts" setup>
import { getAccountInfoApi, logoutApi } from '@/api/login'
import router from '@/router'
import { ElMessage } from 'element-plus'
import { SwitchButton } from '@element-plus/icons-vue'
import { computed, ref } from 'vue'
import { useUserStore } from '@/stores/user'
import Login from '@/components/Login/index.vue'

const userStore = useUserStore()

// 响应式的显示头像和昵称 —— 优先从全局 store 读取（修改资料后实时同步）
const defaultAvatar = 'https://cube.elemecdn.com/3/7c/3ea6beec64369c2642b92c6726f1epng.png'
const displayAvatar = computed(() => (userStore.userInfo as any).avatarUrl || accountInfo.value.avatarUrl || defaultAvatar)
const displayNickname = computed(() => (userStore.userInfo as any).nickname || accountInfo.value.nickname)

const loginDialogIsVisible = ref(false)
const quitDialogIsVisible = ref(false)
const loginRef = ref(null)

// 处理弹窗关闭事件
function closeDialog() {
  loginDialogIsVisible.value = false
}

// 退出登录
async function toLogout() {
  if (cookie.value && !sysToken.value) {
    await logoutApi().catch(() => {})
  }
  if (isLogin.value) {
    ElMessage.success('已退出登录')
    localStorage.removeItem('cookie')
    localStorage.removeItem('token')
    localStorage.removeItem('loginRole')
    quitDialogIsVisible.value = false
  }
  router.go(0)
}

// 账户信息
const accountInfo = ref({ avatarUrl: '', nickname: '' })

const cookie = computed(() => {
  return localStorage.getItem('cookie')
})

const sysToken = computed(() => {
  return localStorage.getItem('token')
})

const isLogin = computed(() => {
  return !!cookie.value || !!sysToken.value
})

async function getAccountInfo() {
  if (!isLogin.value) {
    localStorage.removeItem('loginRole')
    return
  }
  if (sysToken.value && !localStorage.getItem('loginRole')) {
    localStorage.setItem('loginRole', 'user')
  }
  let res: any = null
  
  try {
    if (sysToken.value) {
      // 优先使用本地 Token 获取系统用户信息
      const { getSysAccountInfoApi } = await import('@/api/login')
      res = await getSysAccountInfoApi()
    } else {
      // 网易云 API
      res = await getAccountInfoApi()
    }
  } catch (error) {
    await logoutApi().catch(() => {})
    localStorage.removeItem('cookie')
    localStorage.removeItem('token')
    localStorage.removeItem('loginRole')
    ElMessage.warning('登录已失效，请重新登录')
    return
  }

  if (!res || res.profile === null || res.code !== 200) {
    await logoutApi().catch(() => {})
    localStorage.removeItem('cookie')
    localStorage.removeItem('token')
    localStorage.removeItem('loginRole')
    ElMessage.warning('登录异常,已退出登录！')
    return
  }
  accountInfo.value = res.profile
  userStore.uid = res.profile.userId
  userStore.getUserData()
}

function toUserDetails() {
  if (localStorage.getItem('loginRole') === 'admin') {
    router.push({ name: 'systemAdmin' })
    return
  }
  router.push({
    name: 'userDetails',
    params: { id: userStore.userInfo.userId },
  })
}

getAccountInfo()
</script>

<style lang="less" scoped>
.toLogin {
  display: flex;

  .clickLogin {
    cursor: pointer;
  }

  div {
    display: flex;
    justify-content: center;
    align-items: center;
    margin-left: auto;

    img {
      width: 40px;
      border-radius: 50%;
      vertical-align: middle;
      margin: 0 5px;
      cursor: pointer;
    }

    span {
      color: black;
      font-family: '等线';
      font-size: 15px;
    }
  }

  .userInfo {
    cursor: pointer;
  }

  .quit {
    margin: 0 20px;

    .el-button {
      background-color: #eee;
      color: white;
      border: 0;
    }
  }
}
</style>
