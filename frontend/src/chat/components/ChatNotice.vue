<script setup lang="ts">
import { InfoIcon } from "lucide-vue-next"
import { Alert, AlertDescription } from "@/chat/ui/alert"

defineProps<{ kind: "rag" | "limit" | "reconnecting"; text: string }>()
</script>

<template>
	<Alert class="mx-4 my-1 w-auto bg-muted" :data-kind="kind">
		<InfoIcon aria-hidden="true" />
		<AlertDescription>{{ text }}</AlertDescription>
	</Alert>
</template>
