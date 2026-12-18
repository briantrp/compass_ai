<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { __ } from "@/i18n/translate"
import type { HTMLAttributes } from 'vue'
import { ChevronsUpDownIcon } from 'lucide-vue-next'
import { Button } from '@/chat/ui/button'
import { CollapsibleTrigger } from '@/chat/ui/collapsible'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <CollapsibleTrigger as-child>
    <Button
      :class="cn('size-8', props.class)"
      data-slot="plan-trigger"
      size="icon"
      variant="ghost"
    >
      <ChevronsUpDownIcon class="size-4" />
      <span class="sr-only">{{ __("Toggle plan") }}</span>
    </Button>
  </CollapsibleTrigger>
</template>
