<script setup lang="ts">
import { DropdownMenuItem } from "reka-ui"
</script>

<template>
	<DropdownMenuItem
		class="flex cursor-pointer select-none items-center gap-2 rounded-lg px-2 py-1.5 outline-none data-[highlighted]:bg-cp-hover"
	>
		<slot />
	</DropdownMenuItem>
</template>
