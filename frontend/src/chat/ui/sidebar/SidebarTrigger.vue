<script setup lang="ts">
import type { HTMLAttributes } from 'vue'

import { PanelLeftIcon } from 'lucide-vue-next'
import { cn } from '@/lib/utils'
import { Button } from '@/chat/ui/button'
import { __ } from '@/i18n/translate'
import { useSidebar } from './utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()

const { toggleSidebar, state } = useSidebar()
</script>

<template>
  <Button
    data-sidebar="trigger"
    data-slot="sidebar-trigger"
    :aria-expanded="state === 'expanded'"
    aria-controls="app-sidebar"
    variant="ghost"
    size="icon-sm"
    :class="cn('', props.class)"
    @click="toggleSidebar"
  >
    <PanelLeftIcon class="cn-rtl-flip" />
    <span class="sr-only">{{ state === 'expanded' ? __('Close sidebar') : __('Open sidebar') }}</span>
  </Button>
</template>
