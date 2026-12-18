<script setup lang="ts">
import { DropdownMenuContent, DropdownMenuPortal } from "reka-ui"
import { usePortalTarget } from "@/lib/portal"

const target = usePortalTarget()
</script>

<template>
	<DropdownMenuPortal :to="target">
		<DropdownMenuContent
			align="end"
			:side-offset="4"
			class="z-50 min-w-36 rounded-xl border cp-line bg-cp-bg p-1 text-sm text-cp-text shadow-cp-lg"
		>
			<slot />
		</DropdownMenuContent>
	</DropdownMenuPortal>
</template>
