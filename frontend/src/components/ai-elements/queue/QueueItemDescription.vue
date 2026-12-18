<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

interface QueueItemDescriptionProps {
  completed?: boolean
  class?: HTMLAttributes['class']
}

const props = withDefaults(
  defineProps<QueueItemDescriptionProps>(),
  {
    completed: false,
  },
)
</script>

<template>
  <div
    :class="
      cn(
        'ml-6 text-xs',
        props.completed
          ? 'text-muted-foreground/40 line-through'
          : 'text-muted-foreground',
        props.class,
      )
    "
  >
    <slot />
  </div>
</template>
