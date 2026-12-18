import type { BootTransport } from "@/types/boot"
import { connectRealtime, type RealtimeConnection } from "./realtime"

let transport: BootTransport | null = null
let connection: RealtimeConnection | null = null

export function setTransport(value: BootTransport | null): void {
	transport = value
}

export function transportLang(): string {
	return transport?.lang ?? "en"
}

/** One socket per page, opened on first use so a page without chat never connects. */
export function getRealtime(): RealtimeConnection {
	if (!connection) {
		if (!transport) throw new Error("setTransport() must run before getRealtime()")
		connection = connectRealtime(transport)
	}
	return connection
}

/** Tests inject a fake connection. */
export function setRealtime(value: RealtimeConnection | null): void {
	connection = value
}
