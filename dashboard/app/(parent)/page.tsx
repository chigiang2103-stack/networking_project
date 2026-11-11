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
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">Các con của bạn</h1>
      <Gate state={list}>
        {(children) =>
          children.length === 0 ? (
            <Empty title="Chưa có trẻ nào" hint="Thêm biệt danh và năm sinh của con ở biểu mẫu bên dưới, rồi tạo mã ghép đôi cho máy tính của con." />
          ) : (
            <ul className="grid gap-3 sm:grid-cols-2">
              {children.map((c) => (
                <li key={c.id}>
                  <Link href={`/children/${c.id}`} className="flex min-h-14 items-center justify-between rounded-lg border bg-card p-4 hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
                    <span>
                      <span className="block text-lg font-medium">{c.nickname}</span>
                      <span className="text-sm text-muted-foreground">Sinh năm {c.birth_year}</span>
                    </span>
                    <ChevronRight aria-hidden />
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
              <Input id="nick" required maxLength={64} value={nickname} onChange={(e) => setNickname(e.target.value)} className="h-11" />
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
