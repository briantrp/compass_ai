import type { ApiError } from "@/api/errors"

export type LoadState =
	| { status: "idle" }
	| { status: "loading" }
	| { status: "ready" }
	| { status: "error"; error: ApiError }
