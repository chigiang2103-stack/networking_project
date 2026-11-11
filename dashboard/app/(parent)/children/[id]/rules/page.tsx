"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { Plus, X } from "lucide-react"
import { ConflictBanner } from "@/components/conflict-banner"
import { DomainList } from "@/components/domain-list"
import { ErrorBox, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { usePolicy } from "@/hooks/use-policy"
import { isSha256 } from "@/lib/domain"
import type { AppRule, Category, PolicyInput } from "@/lib/types"

const CATEGORIES: [Category, string][] = [
  ["education", "Học tập"],
  ["entertainment", "Giải trí"],
  ["social", "Mạng xã hội"],
  ["game", "Trò chơi"],
  ["inappropriate", "Nội dung không phù hợp"],
  ["uncategorized", "Chưa phân loại"],
  ["vpn_proxy", "VPN và proxy (né bộ lọc)"],
]

function Editor({ body, saving, onSave }: { body: PolicyInput; saving: boolean; onSave: (e: (c: PolicyInput) => PolicyInput) => Promise<boolean> }) {
  const [block, setBlock] = useState(body.domains.block)
  const [allow, setAllow] = useState(body.domains.allow)
  const [cats, setCats] = useState<Category[]>(body.domains.block_categories)
  const [safe, setSafe] = useState(body.domains.safesearch)
  const [doh, setDoh] = useState(body.domains.block_doh)
  const [apps, setApps] = useState<AppRule[]>(body.apps.block)
  const [appName, setAppName] = useState("")
  const [appHash, setAppHash] = useState("")
  const [appErr, setAppErr] = useState<string | null>(null)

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

  const toggleCat = (c: Category, on: boolean) => setCats(on ? [...cats, c] : cats.filter((x) => x !== c))

  function submit(e: React.FormEvent) {
    e.preventDefault()
    void onSave((cur) => ({
      ...cur,
      apps: { ...cur.apps, block: apps },
      domains: { block, allow, block_categories: cats, safesearch: safe, block_doh: doh },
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
          <CardTitle>Nhóm trang web bị chặn</CardTitle>
        </CardHeader>
        <CardContent>
          <fieldset className="grid gap-1 sm:grid-cols-2">
            <legend className="sr-only">Nhóm bị chặn</legend>
            {CATEGORIES.map(([c, label]) => (
              <div key={c} className="flex min-h-11 items-center gap-3">
                <Checkbox id={`cat-${c}`} checked={cats.includes(c)} onCheckedChange={(v) => toggleCat(c, v === true)} />
                <Label htmlFor={`cat-${c}`} className="min-h-6 flex-1 py-2">
                  {label}
                </Label>
              </div>
            ))}
          </fieldset>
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
      <Gate state={p}>{(pol) => <Editor key={pol.version} body={pol.body} saving={p.saving} onSave={p.save} />}</Gate>
    </div>
  )
}
