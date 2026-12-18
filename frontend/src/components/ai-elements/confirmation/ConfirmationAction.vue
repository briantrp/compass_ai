<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { Button } from '@/chat/ui/button'
</script>

<template>
  <Button class="h-8 px-3 text-sm" type="button" v-bind="$attrs">
    <slot />
  </Button>
</template>
