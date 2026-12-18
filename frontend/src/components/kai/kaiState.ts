import type { StreamState } from "@/api/stream"

export type KaiState = "idle" | "thinking" | "speaking"

export function kaiStateFor(stream: StreamState): KaiState {
	if (stream.status === "waiting") return "thinking"
	if (stream.status === "streaming") return stream.text.length > 0 ? "speaking" : "thinking"
	return "idle"
}
