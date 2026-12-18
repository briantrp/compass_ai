<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { CollapsibleContent } from "@/chat/ui/collapsible"

// Changed: plain text, no markdown renderer. The model's thoughts are untrusted and not formatted.
defineProps<{ text?: string }>()
</script>

<template>
	<CollapsibleContent
		class="mt-2 text-sm text-muted-foreground outline-none data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:animate-in data-[state=open]:fade-in-0"
	>
		<slot>
			<p class="max-h-40 overflow-y-auto whitespace-pre-wrap border-l-2 pl-3 italic leading-snug">{{ text }}</p>
		</slot>
	</CollapsibleContent>
</template>
