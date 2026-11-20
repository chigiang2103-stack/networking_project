"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { Sparkles } from "lucide-react"
import { GlassLogo, GlassStage } from "@/components/glass/stage"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError, errText, send, setCsrf } from "@/lib/api"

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
      const r = await send<{ csrf_token: string }>("/api/auth/login", "POST", { email, password })
      setCsrf(r.csrf_token)
      router.replace("/")
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? "Sai email hoặc mật khẩu" : errText(err))
      setBusy(false)
    }
  }

  return (
    <GlassStage>
      <main className="g-center">
        <section className="g-hero">
          <span className="g-chip g-glass g-sheen">
            <Sparkles aria-hidden /> Người Bạn Đồng Hành · Minh bạch &amp; Đồng thuận
          </span>
          <h1 className="g-h1">
            <span className="ln">
              <span>Cùng con dùng máy</span>
            </span>
            <span className="ln">
              <span>vừa đủ, minh bạch</span>
            </span>
          </h1>
          <p className="g-blurb">Bé luôn thấy biểu tượng OGK và biết luật nào đang áp dụng. Không chụp màn hình, không lưu lịch sử URL. Dữ liệu tự xóa sau 90 ngày.</p>
        </section>
        <form onSubmit={submit} className="g-panel g-card big g-sheen flex flex-col gap-4" aria-labelledby="login-h">
          <div className="flex items-center gap-3">
            <GlassLogo />
            <div>
              <h2 id="login-h" className="text-xl font-bold">
                Đăng nhập
              </h2>
              <p className="text-sm text-[var(--ink-muted)]">Dành cho phụ huynh</p>
            </div>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} className="h-12" />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="password">Mật khẩu</Label>
            <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} className="h-12" />
          </div>
          {error && (
            <p role="alert" className="text-sm font-semibold text-destructive">
              {error}
            </p>
          )}
          <button type="submit" disabled={busy} className="g-btn fill h-12 justify-center text-base" style={{ height: 48 }}>
            {busy ? "Đang đăng nhập…" : "Đăng nhập"}
          </button>
        </form>
      </main>
    </GlassStage>
  )
}
