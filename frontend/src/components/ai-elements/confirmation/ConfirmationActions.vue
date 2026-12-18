<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { useConfirmationContext } from './context'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()

const { state } = useConfirmationContext()
</script>

<template>
  <div
    v-if="state === 'approval-requested'"
    :class="
      cn('flex items-center justify-end gap-2 self-end', props.class)
    "
    v-bind="$attrs"
  >
    <slot />
  </div>
</template>
