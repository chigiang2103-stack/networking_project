"use client"

import { useState } from "react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { errText, send } from "@/lib/api"

/** Change one's own password; every other open session of the account is closed by the server. */
export function PasswordForm() {
  const [old, setOld] = useState("")
  const [next, setNext] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setErr(null)
    try {
      await send("/api/auth/password", "POST", {
        old_password: old,
        new_password: next,
      })
      setOld("")
      setNext("")
      toast.success("Đã đổi mật khẩu. Các phiên đăng nhập khác đã bị đóng")
    } catch (e) {
      setErr(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <div className="flex flex-col gap-2">
          <Label htmlFor="pw-old">Mật khẩu hiện tại</Label>
          <Input
            id="pw-old"
            type="password"
            autoComplete="current-password"
            required
            value={old}
            onChange={(e) => setOld(e.target.value)}
          />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="pw-new">Mật khẩu mới, ít nhất 10 ký tự</Label>
          <Input
            id="pw-new"
            type="password"
            autoComplete="new-password"
            required
            minLength={10}
            value={next}
            onChange={(e) => setNext(e.target.value)}
          />
        </div>
        <Button type="submit" variant="outline" disabled={busy}>
          Đổi mật khẩu
        </Button>
      </div>
      {err && (
        <p role="alert" className="text-sm font-medium text-destructive">
          {err}
        </p>
      )}
    </form>
  )
}
