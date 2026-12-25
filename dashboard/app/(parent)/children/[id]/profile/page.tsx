"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { Check, CircleCheck, CircleDashed } from "lucide-react"
import { useChild } from "@/components/child-context"
import { ConfirmDialog } from "@/components/confirm-dialog"
import { ConflictBanner } from "@/components/conflict-banner"
import { Danger } from "@/components/danger-zone"
import { ErrorBox, Gate } from "@/components/states"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { usePolicy } from "@/hooks/use-policy"
import {
  applyPreset,
  matchPreset,
  PRESETS,
  recommended,
  type PresetKey,
} from "@/lib/presets"
import { formatVn } from "@/lib/time"
import { cn } from "@/lib/utils"

export default function ProfilePage() {
  const { id } = useParams<{ id: string }>()
  const child = useChild()
  const p = usePolicy(id)
  const [ask, setAsk] = useState<PresetKey | null>(null)
  const age = new Date().getFullYear() - child.birth_year
  const rec = recommended(child.birth_year)

  async function apply() {
    if (!ask) return
    if (await p.save((cur) => applyPreset(cur, ask))) setAsk(null)
  }

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>Bé {child.nickname}</CardTitle>
          <CardDescription>
            Sinh năm {child.birth_year}, năm nay {age} tuổi. OGK chỉ lưu năm
            sinh, không lưu ngày sinh.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {child.consent_at ? (
            <p className="flex items-start gap-3 text-sm">
              <CircleCheck
                className="mt-0.5 size-5 shrink-0 text-muted-foreground"
                aria-hidden
              />
              <span>
                <strong className="font-semibold">Bé đã đồng ý.</strong> Bé{" "}
                {child.nickname} đọc phần giải thích và bấm đồng ý lúc{" "}
                {formatVn(child.consent_at)}. Bé xem lại được ở trang &quot;OGK
                làm gì?&quot;.
              </span>
            </p>
          ) : (
            <p className="flex items-start gap-3 text-sm">
              <CircleDashed
                className="mt-0.5 size-5 shrink-0 text-muted-foreground"
                aria-hidden
              />
              <span>
                <strong className="font-semibold">Bé chưa xác nhận.</strong> Bấm
                &quot;Xem màn hình của bé&quot; để bé đọc OGK làm gì và tự bấm
                &quot;Em đã hiểu và đồng ý&quot;.
              </span>
            </p>
          )}
        </CardContent>
      </Card>

      <section aria-labelledby="age-h" className="flex flex-col gap-3">
        <div>
          <h2 id="age-h" className="text-base font-semibold">
            Mẫu luật theo tuổi
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Bé càng lớn, luật càng nới. Mẫu chỉ thay số phút, nhóm và mức lọc
            web; lịch tuần và danh sách bạn tự thêm vẫn giữ nguyên.
          </p>
        </div>
        {p.conflict && <ConflictBanner onReload={p.reload} />}
        {p.error && p.data && <ErrorBox message={p.error} onRetry={p.reload} />}
        <Gate state={p}>
          {(pol) => {
            const cur = matchPreset(pol.body)
            return (
              <>
                <div className="grid gap-3 md:grid-cols-3">
                  {PRESETS.map((x) => (
                    <button
                      key={x.key}
                      type="button"
                      aria-pressed={cur === x.key}
                      onClick={() => cur !== x.key && setAsk(x.key)}
                      className={cn(
                        "flex flex-col gap-2 rounded-xl border bg-card p-5 text-left transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                        cur === x.key
                          ? "border-primary ring-1 ring-primary"
                          : "hover:bg-muted"
                      )}
                    >
                      <span className="text-sm text-muted-foreground">
                        {x.label}
                      </span>
                      <span className="text-base font-semibold">{x.tone}</span>
                      <ul className="flex flex-col gap-1 text-sm text-muted-foreground">
                        {x.points.map((t) => (
                          <li key={t}>{t}</li>
                        ))}
                      </ul>
                      <span className="mt-auto pt-3 text-sm font-medium">
                        {cur === x.key ? (
                          <span className="inline-flex items-center gap-1">
                            <Check className="size-4" aria-hidden /> Đang áp
                            dụng
                          </span>
                        ) : rec === x.key ? (
                          `Gợi ý cho ${age} tuổi`
                        ) : (
                          "Áp dụng mẫu này"
                        )}
                      </span>
                    </button>
                  ))}
                </div>
                {!cur && (
                  <p className="text-sm text-muted-foreground">
                    Luật hiện tại đã được bạn chỉnh riêng, không trùng mẫu nào.
                  </p>
                )}
              </>
            )
          }}
        </Gate>
      </section>

      <Danger childId={id} onWiped={() => p.reload()} />

      <ConfirmDialog
        open={ask !== null}
        onOpenChange={(o) => !o && setAsk(null)}
        title={`Áp dụng mẫu ${PRESETS.find((x) => x.key === ask)?.label ?? ""}?`}
        description="Số phút mỗi ngày, giới hạn từng nhóm và mức lọc web sẽ đổi theo mẫu. Bé thấy thay đổi trong mục Luật."
        confirmLabel="Áp dụng"
        busy={p.saving}
        onConfirm={apply}
      />
    </div>
  )
}
