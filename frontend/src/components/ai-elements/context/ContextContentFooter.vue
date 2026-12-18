<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { computed } from 'vue'
import { __ } from '@/i18n/translate'
import { useContextValue } from './context'

// Changed: total tokens instead of a price (tokenlens is not used, Compass has no price list in Phase 1).
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()

const { usage, usedTokens } = useContextValue()

const total = computed(() => new Intl.NumberFormat().format(usage.value?.totalTokens ?? usedTokens.value))
</script>

<template>
  <div
    :class="
      cn(
        'flex w-full items-center justify-between gap-3 bg-secondary p-3 text-xs',
        props.class,
      )
    "
  >
    <slot v-if="$slots.default" />

    <template v-else>
      <span class="text-muted-foreground">{{ __("Total tokens") }}</span>
      <span>{{ total }}</span>
    </template>
  </div>
</template>
