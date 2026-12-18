<script setup lang="ts">
const model = defineModel<string>({ default: "" })
</script>

<template>
	<!-- eslint-disable-next-line vuejs-accessibility/form-control-has-label -- label comes from the caller (aria-label) -->
	<textarea
		v-model="model"
		class="w-full rounded-xl border cp-line bg-cp-bg px-3 py-2 text-sm text-cp-text placeholder:text-cp-subtle disabled:opacity-60"
	></textarea>
</template>
