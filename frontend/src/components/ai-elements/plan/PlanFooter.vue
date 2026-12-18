<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { CardFooter } from '@/chat/ui/card'
</script>

<template>
  <CardFooter data-slot="plan-footer">
    <slot />
  </CardFooter>
</template>
