<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { CardDescription } from '@/chat/ui/card'
import { cn } from '@/lib/utils'
import Shimmer from '../shimmer/Shimmer.vue'
import { usePlan } from './context'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()

const { isStreaming } = usePlan()
</script>

<template>
  <CardDescription
    :class="cn('text-balance', props.class)"
    data-slot="plan-description"
  >
    <Shimmer v-if="isStreaming">
      <slot />
    </Shimmer>
    <slot v-else />
  </CardDescription>
</template>
