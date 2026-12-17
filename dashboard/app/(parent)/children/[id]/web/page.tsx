"use client"

import { useState } from "react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { ConflictBanner } from "@/components/conflict-banner"
import { DomainList } from "@/components/domain-list"
import { ErrorBox, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { usePolicy } from "@/hooks/use-policy"
import { cn } from "@/lib/utils"
import type { Category, PolicyInput } from "@/lib/types"

type Level = "block" | "limit" | "allow"
// "Hạn chế" only exists for the four groups that have a daily budget on the "Giờ dùng máy" page
const LIMITABLE: Category[] = ["education", "entertainment", "social", "game"]
const LEVELS: [Level, string][] = [
  ["block", "Chặn"],
  ["limit", "Hạn chế"],
  ["allow", "Cho phép"],
]
const LEVEL_ON: Record<Level, string> = {
  block: "bg-destructive/20 text-destructive",
  limit: "bg-sun-soft text-sun",
  allow: "bg-foreground/15 text-foreground",
}

const CATEGORIES: [Category, string][] = [
  ["education", "Học tập"],
  ["entertainment", "Giải trí"],
  ["social", "Mạng xã hội"],
  ["game", "Trò chơi"],
  ["inappropriate", "Nội dung không phù hợp"],
  ["uncategorized", "Chưa phân loại"],
  ["vpn_proxy", "VPN và proxy (né bộ lọc)"],
]

function Editor({ childId, body, saving, onSave }: { childId: string; body: PolicyInput; saving: boolean; onSave: (e: (c: PolicyInput) => PolicyInput) => Promise<boolean> }) {
  const groupBudget = body.quota.groups
  const [block, setBlock] = useState(body.domains.block)
  const [allow, setAllow] = useState(body.domains.allow)
  const [level, setLevel] = useState<Record<string, Level>>(() =>
    Object.fromEntries(CATEGORIES.map(([c]) => [c, body.domains.block_categories.includes(c) ? "block" : body.domains.limit_categories?.includes(c) ? "limit" : "allow"])),
  )
  const [safe, setSafe] = useState(body.domains.safesearch)
  const [doh, setDoh] = useState(body.domains.block_doh)
  const pick = (l: Level) => CATEGORIES.map(([c]) => c).filter((c) => level[c] === l)

  function submit(e: React.FormEvent) {
    e.preventDefault()
    void onSave((cur) => ({
      ...cur,
      domains: { block, allow, block_categories: pick("block"), limit_categories: pick("limit"), safesearch: safe, block_doh: doh },
    }))
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>Tên miền</CardTitle>
          <CardDescription>Chỉ nhập tên miền, không nhập địa chỉ đầy đủ. Danh sách cho phép được ưu tiên hơn nhóm bị chặn.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-6">
          <DomainList id="dom-block" label="Tên miền bị chặn" hint="Máy của con không vào được các trang này." items={block} onChange={setBlock} />
          <DomainList id="dom-allow" label="Tên miền luôn cho phép" hint="Dùng khi một trang bị chặn nhầm." items={allow} onChange={setAllow} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Danh mục nội dung</CardTitle>
          <CardDescription>
            Chặn theo danh mục tên miền; không giải mã HTTPS, không lưu từng URL. <strong className="font-medium text-foreground">Hạn chế</strong>: con vẫn vào được, thời gian tính vào ngân sách và khung giờ của nhóm ở mục Ứng dụng & Khung giờ; hết ngân sách thì chặn đến hết ngày.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col divide-y">
          {CATEGORIES.map(([c, label]) => {
            const budget = groupBudget[c]
            return (
              <fieldset key={c} className="grid gap-2 py-3 first:pt-0 last:pb-0 sm:grid-cols-[1fr_auto] sm:items-center">
                <legend className="sr-only">{label}</legend>
                <span aria-hidden className="font-medium">
                  {label}
                </span>
                <div className="flex w-fit shrink-0 gap-1 rounded-full bg-muted p-1 whitespace-nowrap">
                  {LEVELS.filter(([l]) => l !== "limit" || LIMITABLE.includes(c)).map(([l, text]) => (
                    <label key={l} className={cn("flex min-h-10 cursor-pointer items-center rounded-full px-4 text-sm font-medium transition-colors has-focus-visible:ring-3 has-focus-visible:ring-ring/50", level[c] === l ? LEVEL_ON[l] : "text-muted-foreground hover:text-foreground")}>
                      <input type="radio" name={`lvl-${c}`} value={l} checked={level[c] === l} onChange={() => setLevel({ ...level, [c]: l })} className="sr-only" />
                      {text}
                    </label>
                  ))}
                </div>
                {level[c] === "limit" && (
                  <p className="text-sm text-muted-foreground sm:col-span-2">
                    {budget == null ? (
                      <>
                        Chưa đặt số phút cho nhóm này nên con vẫn vào thoải mái.{" "}
                        <Link href={`/children/${childId}/apps`} className="font-medium text-foreground underline underline-offset-4">
                          Đặt ngân sách nhóm
                        </Link>
                      </>
                    ) : (
                      `Tối đa ${budget} phút/ngày (dùng chung với ứng dụng cùng nhóm).`
                    )}
                  </p>
                )}
              </fieldset>
            )
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Bảo vệ khi tìm kiếm</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <div className="flex min-h-11 items-center justify-between gap-3">
            <Label htmlFor="safe">Bật SafeSearch (lọc kết quả tìm kiếm)</Label>
            <Switch id="safe" checked={safe} onCheckedChange={setSafe} />
          </div>
          <div className="flex min-h-11 items-center justify-between gap-3">
            <Label htmlFor="doh">Chặn DNS mã hóa (DoH) để không né bộ lọc</Label>
            <Switch id="doh" checked={doh} onCheckedChange={setDoh} />
          </div>
        </CardContent>
      </Card>

      <div>
        <Button type="submit" disabled={saving} className="min-h-11">
          {saving ? "Đang lưu…" : "Lưu thay đổi"}
        </Button>
      </div>
    </form>
  )
}

export default function WebPage() {
  const { id } = useParams<{ id: string }>()
  const p = usePolicy(id)
  return (
    <div className="flex flex-col gap-4">
      {p.conflict && <ConflictBanner onReload={p.reload} />}
      {p.error && p.data && <ErrorBox message={p.error} onRetry={p.reload} />}
      <Gate state={p}>{(pol) => <Editor key={pol.version} childId={id} body={pol.body} saving={p.saving} onSave={p.save} />}</Gate>
    </div>
  )
}
