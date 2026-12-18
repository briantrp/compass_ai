import { io, type Socket } from "socket.io-client"
import type { BootTransport, DeskRealtime } from "@/types/boot"

export interface RealtimeConnection {
	subscribe(event: string, handler: (payload: unknown) => void): () => void
	onReconnect(handler: () => void): () => void
	close(): void
}

export const RETRY_MS = 3000

/** Origin of the socket server: `<origin>/<site_name>`, with the socketio port on a dev page that has a port. */
export function socketUrl(transport: BootTransport, location: Pick<Location, "protocol" | "hostname" | "port" | "origin">): string {
	const host = location.port && transport.socketio_port
		? `${location.protocol}//${location.hostname}:${transport.socketio_port}`
		: location.origin
	return `${host}/${transport.site_name}`
}

/** The desk already holds a socket: reuse it, never open a second one (NEW-21). */
function connectDesk(realtime: DeskRealtime): RealtimeConnection {
	const subscriptions = new Set<() => void>()
	const socket = realtime.socket
	let wasConnected = false
	return {
		subscribe(event, handler) {
			realtime.on(event, handler)
			const stop = () => realtime.off(event, handler)
			subscriptions.add(stop)
			return () => {
				subscriptions.delete(stop)
				stop()
			}
		},
		onReconnect(handler) {
			const listener = () => {
				if (wasConnected) handler()
				wasConnected = true
			}
			socket?.on("connect", listener)
			return () => socket?.off("connect", listener)
		},
		close() {
			// only our own listeners go, the desk keeps its socket
			subscriptions.forEach((stop) => stop())
			subscriptions.clear()
		},
	}
}

/** Pattern: `flow/frontend/src/api/socket.js`. Inside the desk `frappe.realtime` is used instead of a new socket. */
export function connectRealtime(transport: BootTransport): RealtimeConnection {
	const deskRealtime = window.frappe?.realtime
	if (deskRealtime) return connectDesk(deskRealtime)
	const socket: Socket = io(socketUrl(transport, window.location), {
		withCredentials: true,
		reconnectionAttempts: 20,
	})
	let timer: ReturnType<typeof setTimeout> | null = null
	const reconnectHandlers = new Set<() => void>()
	let wasConnected = false

	socket.on("connect_error", () => {
		// socket.io gives up on an auth rejection; ask again after a pause
		if (socket.active || timer) return
		timer = setTimeout(() => {
			timer = null
			socket.connect()
		}, RETRY_MS)
	})
	socket.on("connect", () => {
		if (wasConnected) reconnectHandlers.forEach((handler) => handler())
		wasConnected = true
	})

	return {
		subscribe(event, handler) {
			socket.on(event, handler)
			return () => socket.off(event, handler)
		},
		onReconnect(handler) {
			reconnectHandlers.add(handler)
			return () => reconnectHandlers.delete(handler)
		},
		close() {
			if (timer) clearTimeout(timer)
			reconnectHandlers.clear()
			socket.close()
		},
	}
}
