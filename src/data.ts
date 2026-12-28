/// <reference types="vite/client" />
export const cloud = import.meta.env.MODE === "cloud"
export type Point = [number, number]
export type Fry = {
  id: string
  number: number
  center: Point
  bbox: [number, number, number, number]
  polygon: Point[]
  source: "manual" | "sam"
  predicted: number
  rating: number | null
  features: Record<string, number>
}
export type Summary = {
  id: string
  created: string
  updated: string
  width: number
  height: number
  revision: number
  example: string | null
  score: number | null
  personal: number | null
  count: number
  rated: number
  share?: string | null
  gallery?: string | null
  consent?: number
}
export type Scan = Summary & {fries: Fry[]}
export type Result = Pick<Scan, "width" | "height" | "count" | "rated" | "score" | "personal" | "fries" | "example">
export type Action =
  | {op: "rate"; fry: string; rating: number | null}
  | {op: "add"; a: Point; b: Point}
  | {op: "remove"; fry: string}
export type Phone = {url: string; qr: string; expiry: number}

export const samples: Record<string, string> = {
  classic: "经典细薯",
  thick: "带皮粗薯",
  wave: "波纹薯条",
}
export const localDevice = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)
export const photo = (id:string, size = "preview") => `/api/scans/${id}/${size}`

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response
  try {
    response = await fetch("/api/" + path, {...init, headers: {"X-Fries": "1", ...init?.headers}})
  } catch {
    throw new Error(cloud?"连不上试玩服务，请检查网络或向分享者确认链接是否有效。":"连不上检测服务，请检查电脑上的 FriesDetect 是否在运行。")
  }
  if (!response.ok) {
    const reason = await response.json().catch(() => null)
    throw new Error(typeof reason?.detail === "string" ? reason.detail :
      cloud?"操作未完成，请稍后再试。":"操作未完成，请重试。若反复失败，请检查照片和电脑上的服务。")
  }
  return response.json()
}

export const err = (error: unknown) => error instanceof Error ? error.message : "请求失败，请再试一次。"
export const num = (n: number) => String(n).padStart(2, "0")
export const day = (time: string) => new Date(time).toLocaleString("zh-CN", {
  month: "long", day:"numeric", hour:"2-digit", minute:"2-digit", hour12:false
})
export const topFry = (fries: Fry[]) => fries.reduce<Fry | undefined>((prev, f) =>
  !prev || f.predicted > prev.predicted ? f : prev, undefined)
