<script setup lang="ts">

import { onLaunch, onShow } from '@dcloudio/uni-app'

import { installAuthNavigationGuard } from '@/utils/auth-guard'

import { useUserStore } from '@/stores/user'



const userStore = useUserStore()



onLaunch(async () => {

  await userStore.ensureSession()

  installAuthNavigationGuard()

  await userStore.syncRoute()

})



onShow(() => {

  void userStore.syncRoute()

})

</script>



<style lang="scss">
@use '@/styles/common.scss';
</style>

