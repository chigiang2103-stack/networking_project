"use client"

import { useState } from "react"
import Link from "next/link"
import { ChevronRight, LogOut, Plus } from "lucide-react"
import { useParent } from "@/components/glass/parent-context"
import { GlassLogo, GlassStage } from "@/components/glass/stage"
import { toast } from "sonner"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Empty, Gate } from "@/components/states"
import { useLoad } from "@/hooks/use-load"
import { api, errText, send } from "@/lib/api"
import type { Child } from "@/lib/types"

export default function ChildrenPage() {
  const parent = useParent()
  const list = useLoad(() => api<Child[]>("/api/children"), [])
  const [nickname, setNickname] = useState("")
  const [year, setYear] = useState("")
  const [busy, setBusy] = useState(false)
  const thisYear = new Date().getFullYear()

  async function add(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      await send<Child>("/api/children", "POST", { nickname: nickname.trim(), birth_year: Number(year) })
      setNickname("")
      setYear("")
      list.reload()
      toast.success("Đã thêm trẻ")
    } catch (err) {
      toast.error(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <GlassStage>
      <main className="g-center">
        <section className="g-hero">
          <span className="g-chip g-glass g-sheen">Người Bạn Đồng Hành · Gia đình</span>
          <h1 className="g-h1">
            <span className="ln">
              <span>Các con</span>
            </span>
            <span className="ln">
              <span>của bạn</span>
            </span>
          </h1>
          <p className="g-blurb">Chọn một bé để xem hôm nay, duyệt yêu cầu và chỉnh luật dùng máy.</p>
        </section>
        <div className="g-panel g-card big g-sheen flex flex-col gap-5">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <GlassLogo />
              <span className="truncate text-sm text-[var(--ink-muted)]">{parent?.email}</span>
            </div>
            <button type="button" onClick={parent?.logout} className="g-btn">
              <LogOut aria-hidden /> Đăng xuất
            </button>
          </div>
          <Gate state={list}>
            {(children) =>
              children.length === 0 ? (
                <Empty title="Chưa có bé nào" hint="Thêm biệt danh và năm sinh của bé ở dưới, rồi tạo mã ghép đôi cho máy tính của bé." />
              ) : (
                <ul className="flex flex-col gap-2">
                  {children.map((c) => (
                    <li key={c.id}>
                      <Link href={`/children/${c.id}`} className="group flex items-center gap-4 rounded-2xl border border-[var(--glass-border)] bg-[rgba(var(--ink-rgb),.06)] p-3 transition-colors hover:bg-[rgba(var(--ink-rgb),.12)] focus-visible:outline-2 focus-visible:outline-[var(--g-accent)]">
                        <span aria-hidden className="g-avatar" style={{ width: 48, height: 48, fontSize: 18 }}>
                          {c.nickname.trim().charAt(0).toUpperCase()}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-lg font-semibold">Bé {c.nickname}</span>
                          <span className="text-sm text-[var(--ink-muted)]">Sinh năm {c.birth_year}</span>
                        </span>
                        <ChevronRight aria-hidden className="transition-transform group-hover:translate-x-1" />
                      </Link>
                    </li>
                  ))}
                </ul>
              )
            }
          </Gate>
          <form onSubmit={add} className="grid gap-3 border-t border-[var(--glass-border)] pt-4 sm:grid-cols-[1fr_7rem_auto] sm:items-end" aria-label="Thêm bé">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="nick">Biệt danh</Label>
              <Input id="nick" required maxLength={40} value={nickname} onChange={(e) => setNickname(e.target.value)} className="h-11" />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="year">Năm sinh</Label>
              <Input id="year" type="number" inputMode="numeric" required min={thisYear - 17} max={thisYear} value={year} onChange={(e) => setYear(e.target.value)} className="h-11" />
            </div>
            <button type="submit" disabled={busy} className="g-btn fill justify-center" style={{ height: 44 }}>
              <Plus aria-hidden /> Thêm
            </button>
          </form>
        </div>
      </main>
    </GlassStage>
  )
}
