"use client"

import { useState } from "react"
import { Plus } from "lucide-react"
import { toast } from "sonner"
import { PasswordForm } from "@/components/password-form"
import { TopBar } from "@/components/shell/top-bar"
import { Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useLoad } from "@/hooks/use-load"
import { api, errText, send } from "@/lib/api"
import { formatVn } from "@/lib/time"

type Account = {
  id: number
  email: string
  role: string
  created_at: string
  children: number
}

export default function AdminPage() {
  const list = useLoad(() => api<Account[]>("/api/admin/parents"), [])
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function add(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setErr(null)
    try {
      await send("/api/admin/parents", "POST", { email, password })
      setEmail("")
      setPassword("")
      list.reload()
      toast.success("Đã tạo tài khoản phụ huynh")
    } catch (e) {
      setErr(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-dvh">
      <TopBar />
      <main className="mx-auto flex w-full max-w-3xl flex-col gap-12 px-4 py-10 sm:px-6 lg:py-16">
        <section aria-labelledby="acc-h">
          <h1 id="acc-h" className="text-2xl font-semibold">
            Tài khoản
          </h1>
          <p className="mt-2 mb-6 text-sm text-muted-foreground">
            Người quản trị tạo tài khoản cho phụ huynh. Luật, báo cáo và tên của
            trẻ chỉ phụ huynh của trẻ xem được.
          </p>
          <Gate state={list}>
            {(rows) => (
              <div className="overflow-x-auto rounded-xl border bg-card">
                <table className="w-full text-left text-sm">
                  <thead className="text-muted-foreground">
                    <tr className="border-b">
                      <th className="px-4 py-3 font-medium sm:px-5">Email</th>
                      <th className="px-4 py-3 font-medium sm:px-5">Vai trò</th>
                      <th className="px-4 py-3 text-right font-medium whitespace-nowrap sm:px-5">
                        Số trẻ
                      </th>
                      <th className="hidden px-4 py-3 font-medium whitespace-nowrap sm:table-cell sm:px-5">
                        Tạo lúc
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {rows.map((a) => (
                      <tr key={a.id}>
                        <td className="px-4 py-3 sm:px-5">{a.email}</td>
                        <td className="px-4 py-3 whitespace-nowrap sm:px-5">
                          {a.role === "admin" ? "Quản trị" : "Phụ huynh"}
                        </td>
                        <td className="px-4 py-3 text-right tabular-nums sm:px-5">
                          {a.children}
                        </td>
                        <td className="hidden px-4 py-3 whitespace-nowrap text-muted-foreground tabular-nums sm:table-cell sm:px-5">
                          {formatVn(a.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Gate>
        </section>

        <section aria-labelledby="add-h">
          <h2 id="add-h" className="text-base font-semibold">
            Tạo tài khoản phụ huynh
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Đưa mật khẩu tạm cho phụ huynh và nhắc họ đổi ngay sau khi đăng
            nhập.
          </p>
          <form
            onSubmit={add}
            aria-labelledby="add-h"
            className="mt-4 grid gap-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
          >
            <div className="flex flex-col gap-2">
              <Label htmlFor="new-email">Email</Label>
              <Input
                id="new-email"
                type="email"
                autoComplete="off"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="new-pw">Mật khẩu tạm, ít nhất 10 ký tự</Label>
              <Input
                id="new-pw"
                type="password"
                autoComplete="new-password"
                required
                minLength={10}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={busy}>
              <Plus aria-hidden /> Tạo
            </Button>
          </form>
          {err && (
            <p
              role="alert"
              className="mt-3 text-sm font-medium text-destructive"
            >
              {err}
            </p>
          )}
        </section>

        <section aria-labelledby="pw-h" className="border-t pt-8">
          <h2 id="pw-h" className="mb-4 text-base font-semibold">
            Mật khẩu của bạn
          </h2>
          <PasswordForm />
        </section>
      </main>
    </div>
  )
}
