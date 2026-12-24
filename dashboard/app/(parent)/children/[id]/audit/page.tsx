"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { Empty, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { useLoad } from "@/hooks/use-load"
import { api } from "@/lib/api"
import { actionLabel, actorLabel, diffLines, targetLabel } from "@/lib/audit"
import { formatVn } from "@/lib/time"
import type { AuditPage } from "@/lib/types"

export default function AuditPage() {
  const { id } = useParams<{ id: string }>()
  const [page, setPage] = useState(1)
  const data = useLoad(
    () => api<AuditPage>(`/api/children/${id}/audit?page=${page}`),
    [id, page]
  )

  return (
    <div className="flex flex-col gap-4">
      <Gate state={data}>
        {(d) =>
          d.items.length === 0 ? (
            <Empty
              title="Chưa có thay đổi nào"
              hint="Mỗi lần sửa luật, khóa máy hay gỡ thiết bị đều được ghi lại ở đây."
            />
          ) : (
            <ul className="divide-y rounded-xl border bg-card">
              {d.items.map((it, i) => {
                const lines = diffLines(it.old, it.new)
                return (
                  <li key={`${it.ts}-${i}`} className="px-5 py-4">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                      <p className="font-medium">{actionLabel(it.action)}</p>
                      <p className="text-sm text-muted-foreground">
                        {formatVn(it.ts)}
                      </p>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      {actorLabel(it.actor)}
                      {it.ip ? `, IP ${it.ip}` : ""}
                      {it.target ? `, ${targetLabel(it.target)}` : ""}
                    </p>
                    {lines.length > 0 && (
                      <ul className="mt-2 flex flex-col gap-1 text-sm">
                        {lines.map((l) => (
                          <li key={l} className="break-words">
                            {l}
                          </li>
                        ))}
                      </ul>
                    )}
                  </li>
                )
              })}
            </ul>
          )
        }
      </Gate>
      {(page > 1 || data.data?.has_more) && (
        <div className="flex items-center justify-between">
          <Button
            variant="outline"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            <ChevronLeft aria-hidden /> Trang trước
          </Button>
          <span className="text-sm text-muted-foreground">Trang {page}</span>
          <Button
            variant="outline"
            disabled={!data.data?.has_more}
            onClick={() => setPage(page + 1)}
          >
            Trang sau <ChevronRight aria-hidden />
          </Button>
        </div>
      )}
    </div>
  )
}
