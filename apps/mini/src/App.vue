<script setup lang="ts">
import { onLaunch } from '@dcloudio/uni-app'
import { useUserStore } from '@/stores/user'

onLaunch(async () => {
  const userStore = useUserStore()
  const user = await userStore.bootstrap()
  const pages = getCurrentPages()
  const route = pages.length ? pages[pages.length - 1].route : ''

  if (user) {
    if (user.status === 'active' && route?.startsWith('pages/auth/')) {
      uni.switchTab({ url: '/pages/home/index' })
    } else if (user.status !== 'active' && route !== 'pages/auth/pending') {
      uni.redirectTo({ url: '/pages/auth/pending' })
    }
    return
  }

  if (route && route !== 'pages/auth/login') {
    uni.redirectTo({ url: '/pages/auth/login' })
  }
})
</script>

<style lang="scss">
@import '@/uni.scss';
</style>
