export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail)
  }
}

let csrf: string | null = null
export const setCsrf = (t: string | null) => {
  csrf = t
}

const MESSAGES: Record<number, string> = {
  423: "Tài khoản tạm khóa 15 phút",
  429: "Thao tác quá nhanh, hãy thử lại sau ít phút",
}

function detailOf(body: unknown): string {
  const d = (body as { detail?: unknown } | null)?.detail
  if (typeof d === "string") return d
  if (Array.isArray(d)) return "Dữ liệu chưa hợp lệ, hãy kiểm tra lại"
  return ""
}

export async function api<T>(path: string, init: RequestInit = {}, retried = false): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase()
  const headers = new Headers(init.headers)
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json")
  if (method !== "GET") {
    if (!csrf && !path.startsWith("/api/auth/login") && !path.startsWith("/api/kid/")) {
      csrf = (await api<{ csrf_token: string }>("/api/auth/me")).csrf_token
    }
    if (csrf) headers.set("X-CSRF-Token", csrf)
  }
  let res: Response
  try {
    res = await fetch(path, { ...init, method, headers, credentials: "same-origin" })
  } catch {
    throw new ApiError(0, "Không kết nối được máy chủ")
  }
  if (res.status === 401 && !path.startsWith("/api/kid/") && !path.startsWith("/api/auth/login")) {
    csrf = null
    if (typeof window !== "undefined" && window.location.pathname !== "/login") {
      // full reload also drops the in-memory CSRF token
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.href = "/login"
    }
    throw new ApiError(401, "Hãy đăng nhập lại")
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    if (res.status === 403 && !retried && method !== "GET" && /csrf/i.test(detailOf(body))) {
      csrf = null // stale token: refetch from /api/auth/me once and retry
      return api<T>(path, init, true)
    }
    const fallback = res.status === 401 && path.startsWith("/api/auth/login") ? "Sai email hoặc mật khẩu" : res.status === 404 ? "Không tìm thấy" : "Có lỗi xảy ra, hãy thử lại"
    throw new ApiError(res.status, MESSAGES[res.status] ?? (detailOf(body) || fallback))
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const send = <T>(path: string, method: string, body?: unknown) =>
  api<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) })

export const errText = (e: unknown) => (e instanceof ApiError ? e.detail : "Có lỗi xảy ra, hãy thử lại")
