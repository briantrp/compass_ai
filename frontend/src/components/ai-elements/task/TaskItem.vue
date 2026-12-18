<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang='ts'>
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

interface TaskItemProps {
  class?: HTMLAttributes['class']
}

const props = defineProps<TaskItemProps>()
</script>

<template>
  <div :class="cn('text-sm text-muted-foreground', props.class)">
    <slot />
  </div>
</template>
