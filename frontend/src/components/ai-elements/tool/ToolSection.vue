<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
// "Parameters" and "Result" blocks of the tool card: small heading and a code block.
defineProps<{ title: string; error?: boolean }>()
</script>

<template>
	<div class="space-y-2">
		<h4 class="text-xs font-medium uppercase tracking-wide text-muted-foreground">{{ title }}</h4>
		<pre
			class="overflow-x-auto rounded-md bg-muted/50 p-3 font-mono text-xs"
			:class="error ? 'text-destructive' : 'text-foreground'"
		><slot /></pre>
	</div>
</template>
