<script setup lang="ts">
import { useRoute } from "vue-router"

const route = useRoute()
</script>

<template>
	<section class="p-8">
		<h1 class="text-2xl font-semibold">{{ route.meta.title }}</h1>
	</section>
</template>
