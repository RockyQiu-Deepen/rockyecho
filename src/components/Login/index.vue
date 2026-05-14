<template>
  <div class="login">
    <el-tabs v-model="activeTab" class="loginTabs" stretch>
      <el-tab-pane label="系统用户登录" name="system">
        <div class="sysLoginArea">
          <div class="title">{{ isRegisterMode ? '注册新账号' : '账号密码登录' }}</div>
          <el-form :model="sysLoginForm" class="sysLoginForm" @keyup.enter="isRegisterMode ? handleSysRegister() : handleSysLogin()">
            <el-form-item v-if="!isRegisterMode">
              <el-segmented
                v-model="loginRole"
                :options="loginRoleOptions"
                class="roleSwitch"
              />
            </el-form-item>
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
              {{ isRegisterMode ? '立即注册' : loginRole === 'admin' ? '进入管理端' : '进入用户端' }}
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
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getSysAccountInfoApi, sysLoginApi, sysRegisterApi } from '@/api/login'
import { useRouter } from 'vue-router';
const router = useRouter()

const activeTab = ref('system')
const loginRole = ref<'user' | 'admin'>('user')
const loginRoleOptions = [
  { label: '用户登录', value: 'user' },
  { label: '管理员登录', value: 'admin' },
]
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
      const account: any = await getSysAccountInfoApi()
      const isStaff = Boolean(account?.profile?.is_staff)
      if (loginRole.value === 'admin' && !isStaff) {
        localStorage.removeItem('token')
        localStorage.removeItem('loginRole')
        ElMessage.error('当前账号不是管理员，无法进入管理端')
        return
      }
      localStorage.setItem('loginRole', loginRole.value)
      ElMessage.success(loginRole.value === 'admin' ? '管理员登录成功' : '用户登录成功')
      props.closeDialog()
      await router.push(loginRole.value === 'admin' ? '/systemAdmin' : '/discover/rank')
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
    sysLoginForm.value.password = ''
    sysLoginForm.value.confirmPassword = ''
    loginRole.value = 'user'
  }
})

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

      .roleSwitch {
        width: 100%;
      }
      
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
