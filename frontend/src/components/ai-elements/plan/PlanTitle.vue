<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { CardTitle } from '@/chat/ui/card'
import Shimmer from '../shimmer/Shimmer.vue'
import { usePlan } from './context'

const { isStreaming } = usePlan()
</script>

<template>
  <CardTitle data-slot="plan-title" v-bind="$attrs">
    <Shimmer v-if="isStreaming">
      <slot />
    </Shimmer>
    <slot v-else />
  </CardTitle>
</template>
