<script setup lang="ts">
import { ref, watch } from "vue"
import { FormControl } from "frappe-ui"
import { searchDoctypes } from "@/api/settings"
import { __ } from "@/i18n/translate"

const text = defineModel<string>({ required: true })
defineProps<{ label: string }>()

const suggestions = ref<string[]>([])
let timer: ReturnType<typeof setTimeout> | undefined

watch(text, (value) => {
	clearTimeout(timer)
	if (value.length < 2) {
		suggestions.value = []
		return
	}
	timer = setTimeout(async () => {
		const result = await searchDoctypes(value)
		suggestions.value = result.ok ? result.data.filter((d) => d !== value) : []
	}, 250)
})

function pick(name: string): void {
	text.value = name
	suggestions.value = []
}
</script>

<template>
	<div>
		<FormControl v-model="text" :label="label" autocomplete="off" />
		<ul v-if="suggestions.length" class="mt-1 rounded border cp-line" :aria-label="__('Suggestions')">
			<li v-for="s in suggestions" :key="s">
				<button type="button" class="min-h-[32px] w-full px-3 text-left hover:bg-cp-bg-deep" @click="pick(s)">
					{{ s }}
				</button>
			</li>
		</ul>
	</div>
</template>
