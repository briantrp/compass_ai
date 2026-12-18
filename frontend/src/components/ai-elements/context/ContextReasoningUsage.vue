<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { __ } from "@/i18n/translate"
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { computed } from 'vue'
import { useContextValue } from './context'
import TokensWithCost from './TokensWithCost.vue'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()

const { usage } = useContextValue()

const reasoningTokens = computed(() => usage.value?.reasoningTokens ?? 0)

</script>

<template>
  <slot v-if="$slots.default" />
  <div
    v-else-if="reasoningTokens > 0"
    :class="
      cn('flex items-center justify-between text-xs', props.class)
    "
    v-bind="$attrs"
  >
    <span class="text-muted-foreground">{{ __("Reasoning") }}</span>
    <TokensWithCost
      :tokens="reasoningTokens"
    />
  </div>
</template>
