"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { Eye, EyeOff } from "lucide-react"
import { LoginScene } from "@/components/login-scene"
import { Logo } from "@/components/shell/brand"
import { ThemeSwitch } from "@/components/shell/theme-switch"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError, errText, send, setCsrf } from "@/lib/api"

export default function LoginPage() {
  const router = useRouter()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [shown, setShown] = useState(false)
  const [caps, setCaps] = useState(false)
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
        <div className="flex items-center justify-between">
          <Logo />
          <ThemeSwitch />
        </div>
        <div className="w-full max-w-sm self-center pt-10 pb-4 lg:my-auto lg:py-12">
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
              <div className="relative">
                <Input
                  id="password"
                  type={shown ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  className="pr-11"
                  aria-describedby="caps"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  onKeyDown={(e) => setCaps(e.getModifierState("CapsLock"))}
                  onKeyUp={(e) => setCaps(e.getModifierState("CapsLock"))}
                  onBlur={() => setCaps(false)}
                />
                <button
                  type="button"
                  aria-label={shown ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                  title={shown ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                  onClick={() => setShown(!shown)}
                  className="absolute inset-y-0 right-0 grid w-10 place-items-center rounded-lg text-muted-foreground transition-colors duration-150 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                >
                  {shown ? (
                    <EyeOff className="size-4" strokeWidth={1.75} aria-hidden />
                  ) : (
                    <Eye className="size-4" strokeWidth={1.75} aria-hidden />
                  )}
                </button>
              </div>
              <p
                id="caps"
                role="status"
                className="text-sm text-sun empty:hidden"
              >
                {caps && "Caps Lock đang bật"}
              </p>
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
          <div className="mt-6 flex flex-col gap-1 text-sm text-pretty text-muted-foreground">
            <p>Quên mật khẩu? Nhờ người quản trị OGK cấp lại.</p>
            <p>
              Con muốn xem? Bấm biểu tượng OGK trên máy của mình, không cần mật
              khẩu.
            </p>
          </div>
        </div>
      </div>
      <div className="border-t bg-sidebar px-6 py-6 sm:px-10 lg:flex lg:flex-col lg:justify-center lg:border-t-0 lg:border-l lg:px-12 xl:px-20">
        <LoginScene className="mx-auto w-full max-w-sm lg:max-w-3xl" />
      </div>
    </main>
  )
}
