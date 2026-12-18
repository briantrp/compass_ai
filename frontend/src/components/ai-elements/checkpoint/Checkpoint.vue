<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script lang="ts" setup>
import type { HTMLAttributes } from 'vue'
import { Separator } from '@/chat/ui/separator'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    :class="cn('flex items-center gap-0.5 text-muted-foreground overflow-hidden', props.class)"
    v-bind="$attrs"
  >
    <slot />
    <Separator />
  </div>
</template>
