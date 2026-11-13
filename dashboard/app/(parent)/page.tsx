"use client"

import { useState } from "react"
import Link from "next/link"
import { ChevronRight, Plus } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Empty, Gate } from "@/components/states"
import { useLoad } from "@/hooks/use-load"
import { api, errText, send } from "@/lib/api"
import type { Child } from "@/lib/types"

export default function ChildrenPage() {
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
    <div className="flex flex-col gap-8">
      <div>
        <h1 className="text-3xl font-bold sm:text-4xl">Các con của bạn</h1>
        <p className="mt-1.5 text-muted-foreground">Chọn một bé để xem hôm nay và chỉnh luật dùng máy.</p>
      </div>
      <Gate state={list}>
        {(children) =>
          children.length === 0 ? (
            <Empty title="Chưa có trẻ nào" hint="Thêm biệt danh và năm sinh của con ở biểu mẫu bên dưới, rồi tạo mã ghép đôi cho máy tính của con." />
          ) : (
            <ul className="grid gap-3 sm:grid-cols-2">
              {children.map((c) => (
                <li key={c.id}>
                  <Link href={`/children/${c.id}`} className="group flex items-center gap-4 rounded-2xl border bg-card p-4 transition-colors hover:border-brand focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
                    <span aria-hidden className="flex size-12 shrink-0 items-center justify-center rounded-full bg-brand-soft text-xl font-bold text-accent-foreground">
                      {c.nickname.trim().charAt(0).toUpperCase()}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-lg font-semibold">{c.nickname}</span>
                      <span className="text-sm text-muted-foreground">Sinh năm {c.birth_year}</span>
                    </span>
                    <ChevronRight aria-hidden className="text-muted-foreground transition-transform group-hover:translate-x-1 group-hover:text-brand" />
                  </Link>
                </li>
              ))}
            </ul>
          )
        }
      </Gate>
      <Card>
        <CardHeader>
          <CardTitle>Thêm trẻ</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={add} className="grid gap-4 sm:grid-cols-[1fr_10rem_auto] sm:items-end">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="nick">Biệt danh</Label>
              <Input id="nick" required maxLength={40} value={nickname} onChange={(e) => setNickname(e.target.value)} className="h-11" />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="year">Năm sinh</Label>
              <Input id="year" type="number" inputMode="numeric" required min={thisYear - 17} max={thisYear} value={year} onChange={(e) => setYear(e.target.value)} className="h-11" />
            </div>
            <Button type="submit" disabled={busy} className="min-h-11">
              <Plus aria-hidden /> Thêm
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
