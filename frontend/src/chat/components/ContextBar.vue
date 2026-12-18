<script setup lang="ts">
import { FileTextIcon } from "lucide-vue-next"
import { Badge } from "@/chat/ui/badge"
import { __ } from "@/i18n/translate"

// The title comes from an API answer, never from the form DOM (US-03).
defineProps<{ context: { doctype: string; name: string; title: string } | null; unavailable: boolean }>()
</script>

<template>
	<div v-if="unavailable || context" class="px-4 py-2 text-sm">
		<p v-if="unavailable" class="text-muted-foreground">{{ __("This document is no longer available as context.") }}</p>
		<Badge v-else-if="context" variant="secondary">
			<FileTextIcon aria-hidden="true" />
			<span>{{ context.title }}</span>
		</Badge>
	</div>
</template>
