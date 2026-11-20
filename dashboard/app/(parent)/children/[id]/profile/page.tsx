"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { Check, CircleCheck, CircleDashed } from "lucide-react"
import { useChild } from "@/components/child-context"
import { ConfirmDialog } from "@/components/confirm-dialog"
import { ConflictBanner } from "@/components/conflict-banner"
import { Danger } from "@/components/danger-zone"
import { ErrorBox, Gate } from "@/components/states"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { usePolicy } from "@/hooks/use-policy"
import { applyPreset, matchPreset, PRESETS, recommended, type PresetKey } from "@/lib/presets"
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
            Sinh năm {child.birth_year}, năm nay {age} tuổi. OGK chỉ lưu năm sinh, không lưu ngày sinh.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {child.consent_at ? (
            <p className="flex items-start gap-2">
              <CircleCheck className="mt-0.5 size-5 shrink-0 text-brand" aria-hidden />
              <span>
                <b>Đồng thuận đã ghi nhận.</b> Bé {child.nickname} đã được giải thích phần mềm làm gì và bấm đồng ý lúc {formatVn(child.consent_at)}. Bé xem lại bất cứ lúc nào ở trang &quot;Phần mềm này làm gì?&quot;.
              </span>
            </p>
          ) : (
            <p className="flex items-start gap-2">
              <CircleDashed className="mt-0.5 size-5 shrink-0" aria-hidden />
              <span>
                <b>Bé chưa xác nhận.</b> Bấm &quot;Máy của Trẻ (Agent)&quot; ở trên cùng để bé đọc OGK làm gì và tự bấm &quot;Em đã hiểu và đồng ý&quot;.
              </span>
            </p>
          )}
        </CardContent>
      </Card>

      <section aria-labelledby="age-h" className="flex flex-col gap-3">
        <div>
          <h3 id="age-h" className="text-lg font-bold">
            Quy tắc theo độ tuổi
          </h3>
          <p className="text-sm text-muted-foreground">Mức kiểm soát nới dần khi bé lớn lên. Phần mềm là &quot;giàn giáo tạm thời&quot;, hướng tới việc bé tự điều chỉnh. Mẫu thay hạn mức, nhóm và lọc web; lịch tuần và danh sách riêng của bạn giữ nguyên.</p>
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
                        "flex flex-col gap-2 rounded-2xl border p-4 text-left transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                        cur === x.key ? "border-primary bg-brand-soft" : "hover:bg-muted",
                      )}
                    >
                      <span className="text-sm font-semibold text-primary">{x.label}</span>
                      <span className="text-xl font-bold">{x.tone}</span>
                      <ul className="flex flex-col gap-1 text-sm text-muted-foreground">
                        {x.points.map((t) => (
                          <li key={t}>{t}</li>
                        ))}
                      </ul>
                      <span className="mt-auto pt-2 text-sm font-semibold">
                        {cur === x.key ? (
                          <span className="inline-flex items-center gap-1">
                            <Check className="size-4" aria-hidden /> Đang áp dụng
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
                {!cur && <p className="text-sm text-muted-foreground">Luật hiện tại đã được bạn chỉnh riêng, không trùng mẫu nào.</p>}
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
        description="Hạn mức mỗi ngày, ngân sách và khung giờ nhóm, mức lọc web sẽ đổi theo mẫu. Máy của bé nhận luật mới và bé thấy thay đổi trong mục Luật."
        confirmLabel="Áp dụng"
        busy={p.saving}
        onConfirm={apply}
      />
    </div>
  )
}
