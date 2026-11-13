"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { Brand } from "@/components/brand"
import { SlotBars } from "@/components/day-ribbon"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError, send, setCsrf, errText } from "@/lib/api"

// A sample day for the picture on the left: allowed from 7:00 to 21:00.
const DAY = "0".repeat(14) + "1".repeat(28) + "0".repeat(6)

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
    <main className="grid min-h-svh lg:grid-cols-[1.1fr_1fr]">
      <section className="flex flex-col justify-between gap-10 bg-[#10263b] px-6 py-8 text-[#f6f9f8] sm:px-12 lg:py-12">
        <Brand />
        <div>
          <h1 className="max-w-[13ch] text-4xl leading-[1.08] font-bold tracking-tight sm:text-5xl lg:text-6xl">Cùng con dùng máy tính vừa đủ.</h1>
          <ul className="mt-6 flex max-w-md flex-col gap-2.5 text-[#f6f9f8]/75 lg:mt-8 lg:text-lg">
            <li>Con luôn thấy biểu tượng OGK và biết luật nào đang áp dụng.</li>
            <li>Con xem được đúng những gì bố mẹ xem.</li>
            <li>Dữ liệu tự xóa sau 90 ngày.</li>
          </ul>
        </div>
        <SlotBars row={DAY} onInk className="h-10 lg:h-14" />
      </section>
      <section className="flex items-center px-6 py-10 sm:px-12">
        <form onSubmit={submit} className="mx-auto flex w-full max-w-sm flex-col gap-5">
          <div>
            <h2 className="text-2xl font-bold">Đăng nhập</h2>
            <p className="mt-1 text-muted-foreground">Dành cho phụ huynh: xem hôm nay của con và chỉnh luật dùng máy.</p>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} className="h-12 bg-card" />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="password">Mật khẩu</Label>
            <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} className="h-12 bg-card" />
          </div>
          {error && (
            <p role="alert" className="text-sm font-medium text-destructive">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy} className="h-12 text-base">
            {busy ? "Đang đăng nhập…" : "Đăng nhập"}
          </Button>
        </form>
      </section>
    </main>
  )
}
