<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { ArrowDownIcon } from "lucide-vue-next"
import { Button } from "@/chat/ui/button"
import { __ } from "@/i18n/translate"
import { useConversationContext } from "./context"

const { isAtBottom, scrollToBottom } = useConversationContext()
</script>

<template>
	<Button
		v-if="!isAtBottom"
		variant="outline"
		size="sm"
		class="absolute bottom-3 left-1/2 -translate-x-1/2 rounded-full shadow-sm"
		@click="scrollToBottom"
	>
		<ArrowDownIcon aria-hidden="true" />
		{{ __("Jump to latest") }}
	</Button>
</template>
