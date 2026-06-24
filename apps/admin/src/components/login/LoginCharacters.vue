<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps<{
  isTyping: boolean
  passwordFocused: boolean
  showPassword: boolean
  passwordLength: number
}>()

const mouse = ref({ x: 0, y: 0 })
const blink = ref([false, false, false])
const peeking = ref(false)
const timers = new Set<ReturnType<typeof setTimeout>>()

function trackTimeout(fn: () => void, ms: number) {
  const id = setTimeout(() => {
    timers.delete(id)
    fn()
  }, ms)
  timers.add(id)
  return id
}

function clearTimers() {
  timers.forEach((id) => clearTimeout(id))
  timers.clear()
}

function onMouseMove(e: MouseEvent) {
  mouse.value = { x: e.clientX, y: e.clientY }
}

function scheduleBlink(index: number) {
  trackTimeout(() => {
    blink.value[index] = true
    trackTimeout(() => {
      blink.value[index] = false
      scheduleBlink(index)
    }, 140)
  }, 2800 + Math.random() * 3200)
}

function eyeOffset(el: HTMLElement | null, max = 9) {
  if (props.passwordFocused) return { x: -7, y: -8 }
  if (props.isTyping) return { x: 5, y: 2 }
  if (!el) return { x: 0, y: 0 }
  const rect = el.getBoundingClientRect()
  const cx = rect.left + rect.width / 2
  const cy = rect.top + rect.height / 2
  const dx = mouse.value.x - cx
  const dy = mouse.value.y - cy
  const dist = Math.min(Math.hypot(dx, dy), max)
  const angle = Math.atan2(dy, dx)
  return { x: Math.cos(angle) * dist, y: Math.sin(angle) * dist }
}

function bodySkew(el: HTMLElement | null) {
  if (props.passwordFocused || props.isTyping) return 0
  if (!el) return 0
  const rect = el.getBoundingClientRect()
  const cx = rect.left + rect.width / 2
  return Math.max(-5, Math.min(5, -(mouse.value.x - cx) / 90))
}

const eyeRefs = ref<(HTMLElement | null)[]>([null, null, null, null, null, null])
const bodyRefs = ref<(HTMLElement | null)[]>([null, null, null])

const eyes = computed(() =>
  eyeRefs.value.map((el, i) => {
    if (i === 0 && peeking.value) return { x: 10, y: 3 }
    return eyeOffset(el, i < 4 ? 8 : 6)
  }),
)

const skews = computed(() => bodyRefs.value.map((el) => bodySkew(el)))

let peekTimer = 0
watch(
  () => [props.passwordLength, props.showPassword] as const,
  ([len, show]) => {
    clearTimeout(peekTimer)
    peeking.value = false
    if (len > 0 && show) {
      const loop = () => {
        peekTimer = window.setTimeout(() => {
          peeking.value = true
          peekTimer = window.setTimeout(() => {
            peeking.value = false
            loop()
          }, 700)
        }, 2200 + Math.random() * 2400)
      }
      loop()
    }
  },
)

onMounted(() => {
  window.addEventListener('mousemove', onMouseMove)
  blink.value.forEach((_, i) => scheduleBlink(i))
})

onUnmounted(() => {
  window.removeEventListener('mousemove', onMouseMove)
  clearTimers()
  clearTimeout(peekTimer)
})
</script>

<template>
  <div class="stage" aria-hidden="true">
    <div
      ref="(el) => (bodyRefs[0] = el as HTMLElement)"
      class="char char-gold"
      :style="{ transform: `skewX(${skews[0]}deg)` }"
      :class="{ shy: passwordFocused }"
    >
      <div class="face" :class="{ peek: peeking }">
        <div
          ref="(el) => (eyeRefs[0] = el as HTMLElement)"
          class="eye"
          :class="{ shut: blink[0] }"
        >
          <span class="pupil" :style="{ transform: `translate(${eyes[0].x}px, ${eyes[0].y}px)` }" />
        </div>
        <div
          ref="(el) => (eyeRefs[1] = el as HTMLElement)"
          class="eye"
          :class="{ shut: blink[0] }"
        >
          <span class="pupil" :style="{ transform: `translate(${eyes[1].x}px, ${eyes[1].y}px)` }" />
        </div>
      </div>
    </div>

    <div
      ref="(el) => (bodyRefs[1] = el as HTMLElement)"
      class="char char-dark"
      :style="{ transform: `skewX(${skews[1]}deg)` }"
      :class="{ shy: passwordFocused }"
    >
      <div class="face face-wide">
        <div
          ref="(el) => (eyeRefs[2] = el as HTMLElement)"
          class="eye eye-sm"
          :class="{ shut: blink[1] }"
        >
          <span class="pupil" :style="{ transform: `translate(${eyes[2].x}px, ${eyes[2].y}px)` }" />
        </div>
        <div
          ref="(el) => (eyeRefs[3] = el as HTMLElement)"
          class="eye eye-sm"
          :class="{ shut: blink[1] }"
        >
          <span class="pupil" :style="{ transform: `translate(${eyes[3].x}px, ${eyes[3].y}px)` }" />
        </div>
      </div>
    </div>

    <div
      ref="(el) => (bodyRefs[2] = el as HTMLElement)"
      class="char char-cream"
      :style="{ transform: `skewX(${skews[2]}deg)` }"
      :class="{ shy: passwordFocused }"
    >
      <div class="face face-round">
        <div
          ref="(el) => (eyeRefs[4] = el as HTMLElement)"
          class="eye eye-xs"
          :class="{ shut: blink[2] }"
        >
          <span class="pupil" :style="{ transform: `translate(${eyes[4].x}px, ${eyes[4].y}px)` }" />
        </div>
        <div
          ref="(el) => (eyeRefs[5] = el as HTMLElement)"
          class="eye eye-xs"
          :class="{ shut: blink[2] }"
        >
          <span class="pupil" :style="{ transform: `translate(${eyes[5].x}px, ${eyes[5].y}px)` }" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stage {
  position: relative;
  width: 100%;
  max-width: 360px;
  height: 280px;
  margin: 0 auto;
}

.char {
  position: absolute;
  transition: transform 0.35s ease, rotate 0.45s ease;
  transform-origin: center bottom;
}

.char-gold {
  left: 12%;
  bottom: 18px;
  width: 108px;
  height: 168px;
  border-radius: 54px 54px 28px 28px;
  background: linear-gradient(165deg, #e8c892 0%, var(--tx-gold) 55%, #a87338 100%);
  box-shadow: 0 18px 40px rgba(197, 142, 75, 0.35);
}

.char-dark {
  left: 34%;
  bottom: 0;
  width: 148px;
  height: 92px;
  border-radius: 46px 46px 22px 22px;
  background: linear-gradient(160deg, #4a433c 0%, var(--tx-sidebar) 70%, #1f1b17 100%);
  box-shadow: 0 14px 32px rgba(42, 37, 32, 0.45);
  z-index: 2;
}

.char-cream {
  right: 8%;
  bottom: 36px;
  width: 78px;
  height: 78px;
  border-radius: 50%;
  background: linear-gradient(145deg, #fff8ee 0%, var(--tx-gold-light) 100%);
  box-shadow: 0 12px 28px rgba(197, 142, 75, 0.22);
}

.shy {
  rotate: -8deg;
}

.face {
  position: absolute;
  top: 34%;
  left: 50%;
  display: flex;
  gap: 14px;
  translate: -50% 0;
  transition: translate 0.4s ease;
}

.face-wide {
  top: 28%;
  gap: 18px;
}

.face-round {
  top: 32%;
  gap: 10px;
}

.peek {
  translate: calc(-50% + 6px) -4px;
}

.eye {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #fff;
  display: grid;
  place-items: center;
  overflow: hidden;
  transition: height 0.12s ease;
}

.eye-sm {
  width: 22px;
  height: 22px;
}

.eye-xs {
  width: 18px;
  height: 18px;
}

.eye.shut {
  height: 4px;
  border-radius: 2px;
}

.pupil {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #1a1a1a;
  transition: transform 0.08s linear;
}

.eye-sm .pupil {
  width: 8px;
  height: 8px;
}

.eye-xs .pupil {
  width: 7px;
  height: 7px;
}

@media (prefers-reduced-motion: reduce) {
  .char,
  .pupil,
  .face {
    transition: none;
  }
}
</style>
