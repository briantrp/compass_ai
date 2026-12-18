<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { CollapsibleContent } from "@/chat/ui/collapsible"
</script>

<template>
	<CollapsibleContent class="mt-2 outline-none">
		<slot />
	</CollapsibleContent>
</template>
