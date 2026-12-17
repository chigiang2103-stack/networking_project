"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { Empty, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { useLoad } from "@/hooks/use-load"
import { api } from "@/lib/api"
import { actionLabel, actorLabel, diffLines } from "@/lib/audit"
import { formatVn } from "@/lib/time"
import type { AuditPage } from "@/lib/types"

export default function AuditPage() {
  const { id } = useParams<{ id: string }>()
  const [page, setPage] = useState(1)
  const data = useLoad(() => api<AuditPage>(`/api/children/${id}/audit?page=${page}`), [id, page])

  return (
    <div className="flex flex-col gap-4">
      <Gate state={data}>
        {(d) =>
          d.items.length === 0 ? (
            <Empty title="Chưa có thay đổi nào" hint="Mọi thay đổi chính sách, lệnh khóa máy, gỡ thiết bị sẽ được ghi lại ở đây." />
          ) : (
            <ul className="flex flex-col gap-3">
              {d.items.map((it, i) => {
                const lines = diffLines(it.old, it.new)
                return (
                  <li key={`${it.ts}-${i}`} className="rounded-lg border p-4">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                      <p className="font-medium">{actionLabel(it.action)}</p>
                      <p className="text-sm text-muted-foreground">{formatVn(it.ts)}</p>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      {actorLabel(it.actor)} · IP {it.ip ?? "—"}
                      {it.target ? ` · ${it.target}` : ""}
                    </p>
                    {lines.length > 0 && (
                      <ul className="mt-2 flex max-h-40 flex-col gap-1 overflow-auto rounded bg-muted p-2 font-mono text-xs">
                        {lines.map((l) => (
                          <li key={l} className="break-all">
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
      <div className="flex items-center justify-between">
        <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)} className="min-h-11">
          <ChevronLeft aria-hidden /> Trang trước
        </Button>
        <span className="text-sm text-muted-foreground">Trang {page}</span>
        <Button variant="outline" disabled={!data.data?.has_more} onClick={() => setPage(page + 1)} className="min-h-11">
          Trang sau <ChevronRight aria-hidden />
        </Button>
      </div>
    </div>
  )
}
