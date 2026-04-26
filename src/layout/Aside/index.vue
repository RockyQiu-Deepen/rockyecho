<template>
  <aside class="w-full h-full bg-[--aside-bg-color]">
    <!-- logo -->
     <div class="flex items-center justify-center h-[60px] cursor-pointer logo-hover mx-6">
       <svg class="mr-2" width="36" height="36" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
         <path d="M 36 75 L 36 32 A 13 13 0 1 1 36 55 L 58 80 C 75 95, 92 82, 92 50 A 42 42 0 1 0 50 8 C 65 8, 77 15, 85 25" fill="none" stroke="#e13e3e" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" />
       </svg>
       <span class="text-2xl text-center font-black">Rocky Echo</span>
     </div>
    <!-- 菜单组件 -->
    <el-menu :default-active="activeMenu">
      <el-menu-item
        v-for="menu of menus"
        :key="menu.name"
        :index="menu.path"
        @click="selectMenu(menu)"
      >
        <!-- 图标 -->
        <i class="iconfont" v-html="menu.icon"></i>
        <!-- 菜单文字 -->
        <span>{{ menu.label }}</span>
      </el-menu-item>
    </el-menu>
  </aside>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { computed } from 'vue'
const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const menus = [
  { name: 'discover', label: '发现', icon: '&#xe609;', path: '/discover/recommend' },
  { name: 'video', label: '视频', icon: '&#xe9f0;', path: '/video' },
  { name: 'dailyRecommend', label: '每日推荐', icon: '&#xe608;', path: '/dailyRecommend' },
  { name: 'myMusic', label: '我的', icon: '&#xe601;', path: '/userDetails' },
]

// 动态计算当前激活的菜单
const activeMenu = computed(() => {
  if (route.path.startsWith('/discover')) return '/discover/recommend'
  if (route.path.startsWith(`/userDetails/${userStore.userInfo.userId}`)) return '/userDetails'
  return route.path // 直接返回当前路由路径
})

function selectMenu(menu: { path: string; name: string }) {
  const hasCookie = !!localStorage.getItem('cookie')
  const hasSysToken = !!localStorage.getItem('token')
  const isLogin = hasCookie || hasSysToken

  if (
    (menu.name == 'myMusic' || menu.name == 'dailyRecommend') &&
    !isLogin
  ) {
    ElMessage.warning('该页面需要登录才能访问')
    return
  }
  // 登录用户的个人用户详情页
  if (menu.name == 'myMusic') {
    if (isLogin) {
      router.push(menu.path + '/' + userStore.userInfo.userId)
    }
    return
  }
  // 其他跳转
  router.push(menu.path)
}

</script>

<style lang="less">
/* Logo 悬停效果 */
.logo-hover {
  position: relative;
  overflow: hidden;
  transition: color 0.4s ease;

  &:hover {
    color: #e13e3e;
  }

  &::after {
    content: '';
    position: absolute;
    bottom: 10px;
    left: 0;
    width: 0;
    height: 2px;
    background-color: #e13e3e;
    transition: width 0.4s ease;
    transform-origin: left;
  }

  &:hover::after {
    width: 100%;
    transform-origin: left;
  }

  &:not(:hover)::after {
    transform-origin: right;
  }
}

.el-menu {
  width: 100%;
  background: var(--aside-bg-color);
  border-right: none !important;

  .el-menu-item {
    height: 48px;
    line-height: 48px;
    color: #333;
    transition: background 0.2s ease;

    i {
      margin-right: 12px;
      font-size: 18px;
    }

    span {
      font-size: 14px;
    }

    &:hover {
      background: #f5f5f5;
    }

    &.is-active {
      color: #e13e3e !important;
      background: #fde2e2;
      font-weight: 500;
      position: relative;
    }
  }

  .el-menu-item-group {
    margin: 16px 0;

    &__title {
      padding: 0 20px;
      color: #666;
      font-size: 12px;
      font-weight: 500;
    }

    .el-menu-item {
      height: 40px;
      line-height: 40px;
      font-size: 13px;
      color: #666;

      span:first-child {
        display: inline-block;
        max-width: 80%;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }

      &.is-active {
        background: transparent;

        &::after {
          display: none;
        }
      }
    }
  }
}
</style>
