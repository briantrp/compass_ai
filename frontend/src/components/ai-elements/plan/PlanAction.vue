<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { CardAction } from '@/chat/ui/card'
</script>

<template>
  <CardAction data-slot="plan-action">
    <slot />
  </CardAction>
</template>
