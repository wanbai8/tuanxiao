<template>
  <view class="page">
    <view class="steps">
      <view v-for="(step, i) in steps" :key="i" class="step card">
        <view class="step-num">{{ step.num }}</view>
        <view class="step-body">
          <text class="step-title">{{ step.title }}</text>
          <text class="step-desc">{{ step.desc }}</text>
        </view>
      </view>
    </view>
    <text class="contact" @tap="contactAdmin">遇到问题？联系管理员</text>
  </view>
</template>

<script setup lang="ts">
const steps = [
  { num: '①', title: '添加群订阅', desc: '搜索群名，确认后自动采集群消息' },
  { num: '②', title: '查看统计', desc: '选择群和时间范围，查询接龙汇总表' },
  { num: '③', title: '核对明细', desc: '删改错误订单后，重新生成统计表' },
  { num: '④', title: '批量群发', desc: '多选群发送文字或图片通知' },
]

function contactAdmin() {
  uni.showToast({ title: '请联系系统管理员', icon: 'none' })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 48rpx;
}

.steps {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.step {
  display: flex;
  gap: 24rpx;
  padding: 32rpx 28rpx;
}

.step-num {
  width: 56rpx;
  height: 56rpx;
  line-height: 56rpx;
  text-align: center;
  background: $color-primary;
  color: #fff;
  border-radius: 50%;
  font-size: 28rpx;
  flex-shrink: 0;
}

.step-title {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.step-desc {
  display: block;
  margin-top: 8rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
  line-height: 1.6;
}

.contact {
  display: block;
  text-align: center;
  margin-top: 48rpx;
  font-size: 28rpx;
  color: $color-primary;
}
</style>
