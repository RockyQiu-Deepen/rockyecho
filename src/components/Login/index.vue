<template>
  <div class="login">
    <el-tabs v-model="activeTab" class="loginTabs" stretch>
      <el-tab-pane label="网易云扫码登录" name="netease">
        <!-- 二维码扫码登录 -->
        <div class="QRCodeLogin">
          <div class="title">扫码登录</div>

          <!-- 扫码图片部分 -->
          <div class="scanfArea" v-show="QRCodeStateCode === 0 ||
            QRCodeStateCode === 800 ||
            QRCodeStateCode === 801
            ">
            <!-- 提示图片 -->
            <div class="hintImg">
              <img src="./img/hint.png" alt="" />
            </div>
            <!-- 二维码 -->
            <div class="QRCode">
              <img :src="QRCodeBase" alt="" />
              <!-- 提示内容 -->
              <p class="hint">使用网易云音乐App扫码登录</p>
            </div>
          </div>

          <!-- 二维码失效刷新 -->
          <div class="QRCodeInvalid" v-show="QRCodeStateCode === 800">
            <el-button type="danger" size="small" @click="updateQRCode">刷新二维码</el-button>
          </div>

          <!-- 扫码确认待确认 -->
          <div class="waitConfirm">
            <img src="./img/waitConfirm.png" v-show="QRCodeStateCode === 802" alt="" />
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="系统用户登录" name="system">
        <div class="sysLoginArea">
          <div class="title">{{ isRegisterMode ? '注册新账号' : '账号密码登录' }}</div>
          <el-form :model="sysLoginForm" class="sysLoginForm" @keyup.enter="isRegisterMode ? handleSysRegister() : handleSysLogin()">
            <el-form-item>
              <el-input v-model="sysLoginForm.username" placeholder="请输入用户名" clearable></el-input>
            </el-form-item>
            <el-form-item v-if="isRegisterMode">
              <el-input v-model="sysLoginForm.email" placeholder="请输入邮箱(选填)" clearable></el-input>
            </el-form-item>
            <el-form-item>
              <el-input v-model="sysLoginForm.password" type="password" placeholder="请输入密码" show-password clearable></el-input>
            </el-form-item>
            <el-form-item v-if="isRegisterMode">
              <el-input v-model="sysLoginForm.confirmPassword" type="password" placeholder="请确认密码" show-password clearable></el-input>
            </el-form-item>
            <el-button type="primary" class="sysLoginBtn" @click="isRegisterMode ? handleSysRegister() : handleSysLogin()">
              {{ isRegisterMode ? '立即注册' : '登录本系统' }}
            </el-button>
          </el-form>
          
          <div class="toggleMode">
             <span @click="isRegisterMode = !isRegisterMode">
                {{ isRegisterMode ? '已有账号？去登录' : '还没有账号？点击注册' }}
             </span>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  getQRCodeKeyApi, getQRCodeBaseApi, checkQRCodeStateApi,
  sysLoginApi, sysRegisterApi
} from '@/api/login'
import { useRouter } from 'vue-router';
const router = useRouter()

const activeTab = ref('netease')
const isRegisterMode = ref(false)
const sysLoginForm = ref({ username: '', password: '', email: '', confirmPassword: '' })

async function handleSysRegister() {
  if (!sysLoginForm.value.username || !sysLoginForm.value.password) {
    ElMessage.warning('用户名和密码不能为空')
    return
  }
  if (sysLoginForm.value.password !== sysLoginForm.value.confirmPassword) {
    ElMessage.warning('两次密码输入不一致')
    return
  }
  try {
    const res: any = await sysRegisterApi({
      username: sysLoginForm.value.username,
      password: sysLoginForm.value.password,
      email: sysLoginForm.value.email
    })
    if (res && res.username) {
      ElMessage.success('注册成功，请使用新账号登录')
      isRegisterMode.value = false // 切换回登录模式
      sysLoginForm.value.password = ''
      sysLoginForm.value.confirmPassword = ''
    } else {
      ElMessage.error('注册异常，未检测到返回数据')
    }
  } catch (error: any) {
    console.error(error)
    let msg = '请检网路状况或确保用户名未被使用'
    if (error.response && error.response.data) {
      if (typeof error.response.data === 'object') {
        const msgs = Object.values(error.response.data).map((v: any) => Array.isArray(v) ? v.join(', ') : v)
        msg = msgs.join('; ')
      } else {
        msg = error.response.data.toString()
      }
    }
    ElMessage.error('注册失败: ' + msg)
  }
}

async function handleSysLogin() {
  if (!sysLoginForm.value.username || !sysLoginForm.value.password) {
    ElMessage.warning('用户名和密码不能为空')
    return
  }
  try {
    const res: any = await sysLoginApi(sysLoginForm.value)
    if (res && res.access) {
      localStorage.setItem('token', res.access)
      ElMessage.success('系统账户登录成功')
      props.closeDialog()
      router.go(0)
    } else {
      ElMessage.error('登录失败: 请检查账号密码')
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('登录异常，请查检后端以及账号是否正确')
  }
}

const props = defineProps({
  loginDialogIsVisible: {
    type: Boolean,
    default: false
  },
  closeDialog: {
    type: Function,
    default: () => { }
  }
})

watch(() => props.loginDialogIsVisible, () => {
  if (!props.loginDialogIsVisible) {
    clearCheckTimer()
  } else {
    toQRCodeLogin()
  }
})


// 二维码的Base64值
const QRCodeBase = ref('')
// 二维码的状态值
const QRCodeState = ref({})
// 二维码的状态码
const QRCodeStateCode = ref(0)
// 监测二维码状态的定时器
let checkTimer: number | undefined = undefined
// 清除监测二维码状态的定时器
function clearCheckTimer() {
  if (checkTimer) {
    clearInterval(checkTimer)
    checkTimer = undefined
  }
}

//二维码登录
async function toQRCodeLogin() {
  // 先生成二维码key值
  const key = await getQRCodeKey()
  // 通过key获取二维码的 base64 编码
  await getQRCodeBase(key)
  // 防抖,如果定时器存在，则先清除定时器
  if (checkTimer) {
    clearCheckTimer()
  }
  // 开启定时器，定时检测二维码的扫描状态
  checkTimer = setInterval(async () => {
    await checkQRCodeState(key)
  }, 1200)
}

onMounted(async () => {
  toQRCodeLogin()
})


// 获取二维码key值
async function getQRCodeKey() {
  const res = await getQRCodeKeyApi()
  return res.data.unikey
}

// 生成二维码Base值
async function getQRCodeBase(key: string) {
  // 每次重新获取二维码时，将二维码的状态值重置
  QRCodeState.value = {}
  QRCodeStateCode.value = 0
  // 通过key获取二维码的 base64 编码
  const res = await getQRCodeBaseApi(key)
  QRCodeBase.value = res.data.qrimg
}

//检测二维码状态是否过期
async function checkQRCodeState(key: string) {
  const res: any = await checkQRCodeStateApi(key)
  // 如果状态码改变了
  if (res.code !== QRCodeStateCode.value) {
    console.log(res)
    if (res.code === 800) {
      clearInterval(checkTimer)
      ElMessage.warning('二维码已过期')
    } else if (res.code === 802) {
      ElMessage.success('扫码成功，请确认是否登录')
    } else if (res.code === 803) {
      clearInterval(checkTimer)
      // 将获取到的 cookie 保存在 localStorage 中
      localStorage.setItem('cookie', res.cookie)
      ElMessage.success('登录成功')
      props.closeDialog()
      // 刷新页面
      router.go(0)
    }
    // 储存新的状态码状态码和状态值
    QRCodeStateCode.value = res.code
    QRCodeState.value = res
  }
}

// 刷新二维码
function updateQRCode() {
  toQRCodeLogin().then(() => ElMessage.success('刷新成功！'))
}

</script>

<style lang="less" scoped>
.login {
  :deep(.el-tabs__nav-wrap) {
    display: flex;
    justify-content: center;
  }

  .sysLoginArea {
    padding: 0 10px;
    height: 300px;
    display: flex;
    flex-direction: column;
    align-items: center;

    .title {
      font-size: 20px;
      color: #000;
      text-align: center;
      margin-bottom: 30px;
    }

    .sysLoginForm {
      width: 250px;
      
      .sysLoginBtn {
        width: 100%;
        margin-top: 10px;
      }
    }

    .toggleMode {
      margin-top: 15px;
      font-size: 14px;
      color: #409EFF;
      cursor: pointer;
      text-align: center;
      width: 100%;

      span:hover {
        text-decoration: underline;
      }
    }
  }

  .QRCodeLogin {
    padding: 0 10px;
    height: 300px;
    display: flex;
    flex-direction: column;
    align-items: center;

    .title {
      font-size: 20px;
      color: #000;
      text-align: center;
    }

    .scanfArea {
      display: flex;
      flex-direction: column;
      align-items: center;

      .hintImg {
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        opacity: 0;
        height: 250px;
        transition: 0.5s;

        img {
          height: 100%;
        }
      }

      .QRCode {
        transition: 0.5s;
        height: 100px;
        width: 220px;

        img {
          width: 100%;
          transition: 0.5s;
        }

        .hint {
          white-space: normal;
          text-align: center;
          line-height: 25px;
          font-size: 16px;
        }
      }

      &:hover {
        .hintImg {
          opacity: 1;
          transform: translate(-150px, -150px);
        }

        .QRCode {
          transform: scale(0.7) translate(150px, 25px);
        }
      }
    }

    .QRCodeInvalid {
      position: absolute;
      bottom: 1rem;
      left: 1rem;
      font-size: 14px;
    }

    .waitConfirm {
      padding: 1rem;

    }

    .selectOther {
      position: absolute;
      bottom: 2rem;
      font-size: large;
      color: skyblue;
      cursor: pointer;

      &:active {
        color: #aaa;
      }
    }
  }
}
</style>
