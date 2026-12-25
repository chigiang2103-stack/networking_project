"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { DayStrip, StripKey } from "@/components/day-strip"
import { Logo } from "@/components/shell/brand"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError, errText, send, setCsrf } from "@/lib/api"

// 06:30–07:00 and 16:00–20:00 allowed; 55 minutes used in the afternoon
const EXAMPLE_ROW =
  "0".repeat(13) + "1" + "0".repeat(18) + "1".repeat(8) + "0".repeat(8)
const EXAMPLE_USE = Array.from(
  { length: 48 },
  (_, i) => ({ 32: 900, 33: 1800, 35: 600 })[i] ?? 0
)

export default function LoginPage() {
  const router = useRouter()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const r = await send<{ csrf_token: string }>("/api/auth/login", "POST", {
        email,
        password,
      })
      setCsrf(r.csrf_token)
      router.replace("/")
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 401
          ? "Sai email hoặc mật khẩu"
          : errText(err)
      )
      setBusy(false)
    }
  }

  return (
    <main className="grid min-h-dvh lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="flex flex-col px-6 py-6 sm:px-10">
        <Logo />
        <div className="my-auto w-full max-w-sm self-center py-12">
          <h1 className="text-2xl font-semibold">
            Đặt giờ dùng máy cho con, con cùng xem được
          </h1>
          <p className="mt-3 text-sm text-muted-foreground">
            OpenGuard Kids không chụp màn hình và không lưu địa chỉ đầy đủ của
            trang web. Dữ liệu tự xóa sau 90 ngày.
          </p>
          <form
            onSubmit={submit}
            className="mt-8 flex flex-col gap-4"
            aria-label="Đăng nhập"
          >
            <div className="flex flex-col gap-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="password">Mật khẩu</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            {error && (
              <p role="alert" className="text-sm font-medium text-destructive">
                {error}
              </p>
            )}
            <Button type="submit" disabled={busy} className="mt-2">
              {busy ? "Đang đăng nhập…" : "Đăng nhập"}
            </Button>
          </form>
        </div>
      </div>
      {/* the product itself instead of a picture: one example day on the strip every page uses */}
      <div className="hidden flex-col justify-center border-l bg-sidebar px-12 lg:flex xl:px-20">
        <p className="text-sm text-muted-foreground">
          Ví dụ một ngày của bé 9 tuổi
        </p>
        <p className="mt-2 text-4xl font-semibold tracking-[-0.02em]">
          Còn 35 phút
        </p>
        <p className="mt-2 text-base text-muted-foreground">
          Đang trong giờ dùng máy, đến 20:00. Đã dùng 55 phút.
        </p>
        <div className="mt-8">
          <DayStrip row={EXAMPLE_ROW} use={EXAMPLE_USE} minute={17 * 60 + 42} />
        </div>
        <div className="mt-6">
          <StripKey who="bé" />
        </div>
      </div>
    </main>
  )
}
