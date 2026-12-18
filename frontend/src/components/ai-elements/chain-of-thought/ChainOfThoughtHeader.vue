<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { __ } from "@/i18n/translate"
import type { HtmlHTMLAttributes } from 'vue'
import { BrainIcon, ChevronDownIcon } from 'lucide-vue-next'
import {
  Collapsible,
  CollapsibleTrigger,
} from '@/chat/ui/collapsible'
import { cn } from '@/lib/utils'
import { useChainOfThought } from './context'

const props = defineProps<{
  class?: HtmlHTMLAttributes['class']
}>()

const { isOpen, setIsOpen } = useChainOfThought()
</script>

<template>
  <Collapsible :open="isOpen" @update:open="setIsOpen">
    <CollapsibleTrigger
      :class="
        cn(
          'flex w-full items-center gap-2 text-muted-foreground text-sm transition-colors hover:text-foreground',
          props.class,
        )
      "
      v-bind="$attrs"
    >
      <BrainIcon class="size-4" />
      <span class="flex-1 text-left">
        <slot>{{ __("Reasoning steps") }}</slot>
      </span>
      <ChevronDownIcon
        :class="
          cn(
            'size-4 transition-transform',
            isOpen ? 'rotate-180' : 'rotate-0',
          )
        "
      />
    </CollapsibleTrigger>
  </Collapsible>
</template>
