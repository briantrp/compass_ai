<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { useConfirmationContext } from './context'

const { state } = useConfirmationContext()
</script>

<template>
  <template v-if="state === 'approval-requested'">
    <slot />
  </template>
</template>
