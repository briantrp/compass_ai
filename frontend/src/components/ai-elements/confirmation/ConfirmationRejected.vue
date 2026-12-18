<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { useConfirmationContext } from './context'

const { approval, state } = useConfirmationContext()
</script>

<template>
  <template
    v-if="
      approval?.approved === false
        && (state === 'approval-responded'
          || state === 'output-denied'
          || state === 'output-available')
    "
  >
    <slot />
  </template>
</template>
