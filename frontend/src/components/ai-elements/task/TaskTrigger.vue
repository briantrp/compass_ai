<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { ChevronDown, Search } from 'lucide-vue-next'
import {
  CollapsibleTrigger,
} from '@/chat/ui/collapsible'
import { cn } from '@/lib/utils'

interface TaskTriggerProps {
  title: string
  class?: HTMLAttributes['class']
}

const props = defineProps<TaskTriggerProps>()
</script>

<template>
  <CollapsibleTrigger as-child :class="cn('group', props.class)">
    <slot>
      <button
        type="button"
        class="flex w-full cursor-pointer items-center gap-2 text-muted-foreground text-sm transition-colors hover:text-foreground"
      >
        <Search class="size-4" />
        <p class="text-sm">
          {{ props.title }}
        </p>
        <ChevronDown
          class="size-4 transition-transform group-data-[state=open]:rotate-180"
        />
      </button>
    </slot>
  </CollapsibleTrigger>
</template>
