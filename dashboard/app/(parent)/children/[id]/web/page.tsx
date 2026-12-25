"use client"

import { useState } from "react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { ConflictBanner } from "@/components/conflict-banner"
import { DomainList } from "@/components/domain-list"
import { Segmented } from "@/components/segmented"
import { ErrorBox, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { usePolicy } from "@/hooks/use-policy"
import { CATEGORIES } from "@/lib/groups"
import type { Category, PolicyInput } from "@/lib/types"

type Level = "block" | "limit" | "allow"
// "Hạn chế" only exists for the four groups that have a daily budget on the "Ứng dụng và khung giờ" page
const LIMITABLE: Category[] = ["education", "entertainment", "social", "game"]
const LEVELS: [Level, string][] = [
  ["block", "Chặn"],
  ["limit", "Hạn chế"],
  ["allow", "Cho phép"],
]
function Editor({
  childId,
  body,
  saving,
  onSave,
}: {
  childId: string
  body: PolicyInput
  saving: boolean
  onSave: (e: (c: PolicyInput) => PolicyInput) => Promise<boolean>
}) {
  const groupBudget = body.quota.groups
  const [block, setBlock] = useState(body.domains.block)
  const [allow, setAllow] = useState(body.domains.allow)
  const [level, setLevel] = useState<Record<string, Level>>(() =>
    Object.fromEntries(
      CATEGORIES.map(([c]) => [
        c,
        body.domains.block_categories.includes(c)
          ? "block"
          : body.domains.limit_categories?.includes(c)
            ? "limit"
            : "allow",
      ])
    )
  )
  const [safe, setSafe] = useState(body.domains.safesearch)
  const [doh, setDoh] = useState(body.domains.block_doh)
  const pick = (l: Level) =>
    CATEGORIES.map(([c]) => c).filter((c) => level[c] === l)

  function submit(e: React.FormEvent) {
    e.preventDefault()
    void onSave((cur) => ({
      ...cur,
      domains: {
        block,
        allow,
        block_categories: pick("block"),
        limit_categories: pick("limit"),
        safesearch: safe,
        block_doh: doh,
      },
    }))
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>Tên miền</CardTitle>
          <CardDescription>
            Nhập tên miền, ví dụ ten-trang.vn. Trang trong danh sách cho phép
            luôn vào được, kể cả khi nhóm của nó bị chặn.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-6">
          <DomainList
            id="dom-block"
            label="Tên miền bị chặn"
            hint="Máy của bé không vào được các trang này."
            items={block}
            onChange={setBlock}
          />
          <DomainList
            id="dom-allow"
            label="Tên miền luôn cho phép"
            hint="Dùng khi một trang bị chặn nhầm."
            items={allow}
            onChange={setAllow}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Danh mục nội dung</CardTitle>
          <CardDescription>
            Chặn cả một nhóm trang web cùng lúc.{" "}
            <strong className="font-medium text-foreground">Hạn chế</strong>: bé
            vẫn vào được nhưng thời gian tính vào số phút và khung giờ của nhóm
            (đặt ở mục Ứng dụng và khung giờ); hết phút thì chặn đến hết ngày.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col divide-y">
          {CATEGORIES.map(([c, label]) => {
            const budget = groupBudget[c]
            return (
              <div
                key={c}
                className="grid gap-2 py-3 first:pt-0 last:pb-0 sm:grid-cols-[1fr_auto] sm:items-center"
              >
                <span aria-hidden className="text-sm font-medium">
                  {label}
                </span>
                <Segmented
                  label={label}
                  className="justify-self-start"
                  options={LEVELS.filter(
                    ([l]) => l !== "limit" || LIMITABLE.includes(c)
                  )}
                  value={level[c]}
                  onChange={(l) => setLevel({ ...level, [c]: l })}
                />
                {level[c] === "limit" && (
                  <p className="text-sm text-muted-foreground sm:col-span-2">
                    {budget == null ? (
                      <>
                        Chưa đặt số phút cho nhóm này nên bé vẫn vào thoải mái.{" "}
                        <Link
                          href={`/children/${childId}/apps`}
                          className="font-medium text-foreground underline underline-offset-4"
                        >
                          Đặt số phút cho nhóm
                        </Link>
                      </>
                    ) : (
                      `Tối đa ${budget} phút/ngày (dùng chung với ứng dụng cùng nhóm).`
                    )}
                  </p>
                )}
              </div>
            )
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Bảo vệ khi tìm kiếm</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <div className="flex min-h-10 items-center justify-between gap-3">
            <Label htmlFor="safe">Bật SafeSearch (lọc kết quả tìm kiếm)</Label>
            <Switch id="safe" checked={safe} onCheckedChange={setSafe} />
          </div>
          <div className="flex min-h-10 items-center justify-between gap-3">
            <Label htmlFor="doh" className="leading-snug">
              Chặn DNS mã hóa (DoH), cách hay dùng để né bộ lọc
            </Label>
            <Switch id="doh" checked={doh} onCheckedChange={setDoh} />
          </div>
        </CardContent>
      </Card>

      <div>
        <Button type="submit" disabled={saving}>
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
      <Gate state={p}>
        {(pol) => (
          <Editor
            key={pol.version}
            childId={id}
            body={pol.body}
            saving={p.saving}
            onSave={p.save}
          />
        )}
      </Gate>
    </div>
  )
}
