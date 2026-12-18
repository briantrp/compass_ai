<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { HoverCard } from '@/chat/ui/hover-card'

const props = withDefaults(defineProps<{
  closeDelay?: number
  openDelay?: number
}>(), {
  closeDelay: 0,
  openDelay: 0,
})
</script>

<template>
  <HoverCard :close-delay="props.closeDelay" :open-delay="props.openDelay">
    <slot />
  </HoverCard>
</template>
