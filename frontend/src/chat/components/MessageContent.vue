<script setup lang="ts">
import { nextTick, ref, shallowRef, watch } from "vue"
import type { SourceItem } from "@/types/chat"
import { SOURCE_PREFIX, renderMarkdown } from "@/utils/markdown"
import CitationPill from "./CitationPill.vue"

const props = defineProps<{ text: string; sources: SourceItem[] }>()
const emit = defineEmits<{ source: [n: number] }>()

const html = ref("")
const root = ref<HTMLElement | null>(null)
// [n] links in the rendered text become real citation components (hover card with the source)
const cites = shallowRef<{ el: HTMLElement; n: number; source: Extract<SourceItem, { accessible: true }> }[]>([])
let token = 0

// The newest text wins: a slow render of an older text must not overwrite a newer one.
watch(
	() => [props.text, props.sources] as const,
	async ([text, sources]) => {
		const mine = ++token
		const rendered = await renderMarkdown(text, sources)
		if (mine === token) html.value = rendered
	},
	{ immediate: true },
)

watch(
	html,
	async () => {
		await nextTick()
		const found: typeof cites.value = []
		for (const link of root.value?.querySelectorAll<HTMLAnchorElement>(`a[href^="${SOURCE_PREFIX}"]`) ?? []) {
			const n = Number(link.getAttribute("href")?.slice(SOURCE_PREFIX.length))
			const source = props.sources.find((item) => item.accessible && item.n === n)
			if (!source?.accessible) continue
			const holder = document.createElement("span")
			link.replaceWith(holder)
			found.push({ el: holder, n, source })
		}
		cites.value = found
	},
	{ flush: "post" },
)

function onClick(event: MouseEvent): void {
	const target = event.target
	if (!(target instanceof Element)) return
	const link = target.closest("a")
	const href = link?.getAttribute("href") ?? ""
	if (!href.startsWith(SOURCE_PREFIX)) return
	event.preventDefault()
	emit("source", Number(href.slice(SOURCE_PREFIX.length)))
}
</script>

<template>
	<!-- Rule 16.8: the only v-html of the app. The input is the output of renderMarkdown (DOMPurify). -->
	<!-- eslint-disable-next-line vue/no-v-html, vuejs-accessibility/click-events-have-key-events, vuejs-accessibility/no-static-element-interactions -->
	<div ref="root" class="cp-md break-words" @click="onClick" v-html="html"></div>
	<Teleport v-for="cite in cites" :key="cite.n + ':' + cites.indexOf(cite)" :to="cite.el">
		<CitationPill :n="cite.n" :source="cite.source" @pick="emit('source', $event)" />
	</Teleport>
</template>
