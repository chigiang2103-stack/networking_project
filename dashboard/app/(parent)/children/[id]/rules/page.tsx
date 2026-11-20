"use client"

import { useState } from "react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { Plus, X } from "lucide-react"
import { ConflictBanner } from "@/components/conflict-banner"
import { DomainList } from "@/components/domain-list"
import { ErrorBox, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { usePolicy } from "@/hooks/use-policy"
import { isSha256 } from "@/lib/domain"
import { APP_GROUPS } from "@/lib/schedule"
import { cn } from "@/lib/utils"
import type { AppRule, Category, PolicyInput } from "@/lib/types"

type Level = "block" | "limit" | "allow"
// "Hạn chế" only exists for the four groups that have a daily budget on the "Giờ dùng máy" page
const LIMITABLE: Category[] = ["education", "entertainment", "social", "game"]
const LEVELS: [Level, string][] = [
  ["block", "Chặn"],
  ["limit", "Hạn chế"],
  ["allow", "Cho phép"],
]
const LEVEL_ON: Record<Level, string> = {
  block: "bg-destructive text-white",
  limit: "bg-sun text-[#10263b]",
  allow: "bg-brand text-brand-foreground",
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
  const [apps, setApps] = useState<AppRule[]>(body.apps.block)
  const [appName, setAppName] = useState("")
  const [appHash, setAppHash] = useState("")
  const [appErr, setAppErr] = useState<string | null>(null)
  const [groupOf, setGroupOf] = useState<Record<string, string>>(body.apps.group_of)
  const [grpName, setGrpName] = useState("")
  const [grp, setGrp] = useState(APP_GROUPS[0][0])

  function addGroup() {
    const name = grpName.trim().toLowerCase() // agent so khớp tên tệp chữ thường
    if (!name || name.length > 128) return
    setGroupOf({ ...groupOf, [name]: grp })
    setGrpName("")
  }

  function addApp(e: React.FormEvent) {
    e.preventDefault()
    const name = appName.trim()
    const hash = appHash.trim().toLowerCase()
    if (!name || name.length > 128) return setAppErr("Hãy nhập tên ứng dụng (ví dụ: game.exe)")
    if (hash && !isSha256(hash)) return setAppErr("SHA-256 gồm đúng 64 ký tự 0-9, a-f")
    setApps([...apps, { name, sha256: hash || null }])
    setAppName("")
    setAppHash("")
    setAppErr(null)
  }

  const pick = (l: Level) => CATEGORIES.map(([c]) => c).filter((c) => level[c] === l)

  function submit(e: React.FormEvent) {
    e.preventDefault()
    void onSave((cur) => ({
      ...cur,
      apps: { ...cur.apps, block: apps, group_of: groupOf },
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
          <CardTitle>Lọc web theo nhóm</CardTitle>
          <CardDescription>
            Chặn theo tên miền, không đọc nội dung trang. <strong className="font-medium text-foreground">Hạn chế</strong>: con vẫn vào được, thời gian tính vào ngân sách của nhóm ở trang Giờ dùng máy; hết ngân sách thì chặn đến hết ngày.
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
                        <Link href={`/children/${childId}/schedule`} className="font-medium text-foreground underline underline-offset-4">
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

      <Card>
        <CardHeader>
          <CardTitle>Ứng dụng bị chặn</CardTitle>
          <CardDescription>Nhập tên tệp ứng dụng. Có thể thêm mã SHA-256 để nhận đúng ứng dụng dù bị đổi tên.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="app-name">Tên ứng dụng</Label>
              <Input id="app-name" value={appName} placeholder="game.exe" onChange={(e) => setAppName(e.target.value)} className="h-11" />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="app-hash">SHA-256 (không bắt buộc)</Label>
              <Input id="app-hash" value={appHash} onChange={(e) => setAppHash(e.target.value)} className="h-11 font-mono" />
            </div>
            <Button type="button" onClick={addApp} className="min-h-11">
              <Plus aria-hidden /> Thêm
            </Button>
          </div>
          {appErr && (
            <p role="alert" className="text-sm font-medium text-destructive">
              {appErr}
            </p>
          )}
          {apps.length === 0 ? (
            <p className="text-sm text-muted-foreground">Chưa chặn ứng dụng nào.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {apps.map((a, i) => (
                <li key={`${a.name}-${i}`} className="flex items-center justify-between gap-2 rounded-lg border p-2 pl-3">
                  <span className="min-w-0">
                    <span className="block break-all font-medium">{a.name}</span>
                    {a.sha256 && <span className="block break-all font-mono text-xs text-muted-foreground">{a.sha256}</span>}
                  </span>
                  <Button type="button" variant="ghost" size="icon" className="size-11 shrink-0" aria-label={`Xóa ${a.name}`} onClick={() => setApps(apps.filter((_, j) => j !== i))}>
                    <X aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Nhóm của ứng dụng</CardTitle>
          <CardDescription>
            Hạn mức theo nhóm (trang Giờ dùng máy) chỉ tính cho ứng dụng được xếp nhóm ở đây. Báo cáo cũng chỉ ghi thời gian dùng của các ứng dụng có trong luật.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="grp-name">Tên ứng dụng</Label>
              <Input id="grp-name" value={grpName} placeholder="game.exe" onChange={(e) => setGrpName(e.target.value)} className="h-11" />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="grp">Nhóm</Label>
              <select id="grp" value={grp} onChange={(e) => setGrp(e.target.value)} className="h-11 rounded-md border bg-background px-3">
                {APP_GROUPS.map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <Button type="button" onClick={addGroup} className="min-h-11">
              <Plus aria-hidden /> Thêm
            </Button>
          </div>
          {Object.keys(groupOf).length === 0 ? (
            <p className="text-sm text-muted-foreground">Chưa xếp nhóm cho ứng dụng nào.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {Object.entries(groupOf).map(([name, g]) => (
                <li key={name} className="flex items-center justify-between gap-2 rounded-lg border p-2 pl-3">
                  <span className="min-w-0">
                    <span className="block break-all font-medium">{name}</span>
                    <span className="block text-xs text-muted-foreground">{APP_GROUPS.find(([k]) => k === g)?.[1] ?? g}</span>
                  </span>
                  <Button type="button" variant="ghost" size="icon" className="size-11 shrink-0" aria-label={`Bỏ nhóm của ${name}`} onClick={() => setGroupOf(Object.fromEntries(Object.entries(groupOf).filter(([k]) => k !== name)))}>
                    <X aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          )}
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

export default function RulesPage() {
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
