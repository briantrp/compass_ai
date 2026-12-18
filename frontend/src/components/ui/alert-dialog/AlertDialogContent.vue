<script setup lang="ts">
import { AlertDialogContent, AlertDialogOverlay, AlertDialogPortal } from "reka-ui"
import { usePortalTarget } from "@/lib/portal"

const target = usePortalTarget()
</script>

<template>
	<AlertDialogPortal :to="target">
		<AlertDialogOverlay class="fixed inset-0 z-40 bg-cp-text-strong/50" />
		<AlertDialogContent
			class="fixed left-1/2 top-1/2 z-50 w-[min(28rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 rounded-2xl border cp-line bg-cp-bg p-6 text-cp-text shadow-xl"
		>
			<slot />
		</AlertDialogContent>
	</AlertDialogPortal>
</template>
