// Port of dotfaces 0.1.0 (MIT), variant "flat", via spikes/s4. Pure functions, no framework.
type Point = [number, number]

export interface Face {
	outline: Point[]
	eyeType: "pill" | "dot" | "oval"
	eyeGap: number
	eyeScale: number
	tilt: number
	offsetX: number
	offsetY: number
	delay: number
}

const hashCode = (s: string): number => {
	let t = 0
	for (let i = 0; i < s.length; i++) {
		t = (t << 5) - t + s.charCodeAt(i)
		t &= t
	}
	return Math.abs(t)
}

const rng = (seed: number): (() => number) => {
	let t = seed >>> 0
	return () => {
		t = (t + 1831565813) >>> 0
		let e = t
		e = Math.imul(e ^ (e >>> 15), e | 1)
		e ^= e + Math.imul(e ^ (e >>> 7), e | 61)
		return ((e ^ (e >>> 14)) >>> 0) / 4294967296
	}
}

/** Eight rounded points, as in the old Lizzy blob: more corners than a circle, no squashing. */
const STAR_POINTS = 8
const STAR_DEPTH = 0.09
const OUTLINE_STEPS = 96

const EYES = ["pill", "dot", "oval"] as const

export function generateFace(name: string): Face {
	const n = rng(hashCode(name))
	// the draws stay so the eyes keep their look; the body is always the same soft star (never an oval)
	n()
	n()
	n()
	n()
	const k = STAR_POINTS
	const a = STAR_DEPTH
	const phi = -Math.PI / 2 / k
	const sq = 1
	const pts: Point[] = []
	let x0 = Infinity
	let x1 = -Infinity
	let y0 = Infinity
	let y1 = -Infinity
	for (let i = 0; i < OUTLINE_STEPS; i++) {
		const t = (i / OUTLINE_STEPS) * Math.PI * 2
		const r = 1 + a * Math.cos(k * (t - phi))
		const x = Math.cos(t) * r
		const y = Math.sin(t) * r * sq
		pts.push([x, y])
		x0 = Math.min(x0, x)
		x1 = Math.max(x1, x)
		y0 = Math.min(y0, y)
		y1 = Math.max(y1, y)
	}
	const cx = (x0 + x1) / 2
	const cy = (y0 + y1) / 2
	const s = Math.max(x1 - x0, y1 - y0) / 2
	return {
		outline: pts.map(([x, y]): Point => [(x - cx) / s, (y - cy) / s]),
		eyeType: EYES[Math.floor(n() * 3)] ?? "pill",
		eyeGap: 6 + n() * 4,
		eyeScale: 0.9 + n() * 0.25,
		tilt: (n() * 2 - 1) * 16,
		offsetX: (n() * 2 - 1) * 5,
		offsetY: -4 + n() * 6,
		delay: -n() * 5,
	}
}

const d = (v: number): number => Math.round(v * 100) / 100
const mid = (a: Point, b: Point): Point => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]

export function outlinePath(o: Point[], cx: number, cy: number, r: number): string {
	const p = o.map(([x, y]): Point => [cx + x * r, cy + y * r])
	const last = p[p.length - 1]
	const first = p[0]
	if (!last || !first) return ""
	const s = mid(last, first)
	let c = `M${d(s[0])} ${d(s[1])}`
	for (let i = 0; i < p.length; i++) {
		const t = p[i]
		const next = p[(i + 1) % p.length]
		if (!t || !next) continue
		const e = mid(t, next)
		c += `Q${d(t[0])} ${d(t[1])} ${d(e[0])} ${d(e[1])}`
	}
	return `${c}Z`
}
