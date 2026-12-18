<script setup lang="ts">
import { computed } from "vue"
import { generateFace, outlinePath } from "./face"
import type { KaiState } from "./kaiState"
import "./kai.css"

const props = defineProps<{ state: KaiState; size: "sm" | "lg" }>()

const px = computed(() => (props.size === "lg" ? 96 : 32))
const face = computed(() => generateFace("Kai"))
const path = computed(() => outlinePath(face.value.outline, 40, 40, 33))
const think = computed(() => props.state === "thinking")
const transform = computed(() => {
	const f = face.value
	const x = 40 + f.offsetX + (think.value ? 1.5 : 0)
	const y = 40 + f.offsetY - (think.value ? 3 : 0)
	return `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${f.tilt.toFixed(1)}) scale(${f.eyeScale.toFixed(2)})`
})
const eyeXs = computed(() => [-face.value.eyeGap, face.value.eyeGap])
</script>

<template>
	<svg
		viewBox="0 0 80 80"
		preserveAspectRatio="xMidYMid meet"
		fill="none"
		aria-hidden="true"
		focusable="false"
		:width="px"
		:height="px"
		:class="['kai', 'aspect-square shrink-0', `kai-${state}`]"
		:style="{ '--kai-d': `${face.delay.toFixed(2)}s` }"
	>
		<g class="kai-body">
			<path :d="path" fill="var(--cp-kai-body)" />
			<g :transform="transform">
				<g class="kai-look">
					<g class="kai-eyes">
						<template v-for="x in eyeXs" :key="x">
							<rect v-if="face.eyeType === 'pill'" :x="x - 2.3" y="-5.5" width="4.6" height="11" rx="2.3" fill="var(--cp-kai-eye)" />
							<circle v-else-if="face.eyeType === 'dot'" :cx="x" cy="0" r="3.7" fill="var(--cp-kai-eye)" />
							<ellipse v-else :cx="x" cy="0" rx="3.2" ry="4.7" fill="var(--cp-kai-eye)" />
						</template>
					</g>
					<ellipse v-if="state === 'speaking'" class="kai-mouth" cx="0" cy="9.5" rx="2.7" ry="2.2" fill="var(--cp-kai-eye)" />
				</g>
			</g>
		</g>
	</svg>
</template>
