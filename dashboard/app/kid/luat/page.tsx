"use client"

import { useState } from "react"
import { CARD } from "@/components/kid"
import { useLoad } from "@/hooks/use-load"
import { api } from "@/lib/api"
import { kidSentence } from "@/lib/audit"
import { formatVnDate } from "@/lib/time"
import type { AuditPage } from "@/lib/types"

export default function KidRulesPage() {
  const [page, setPage] = useState(1)
  const d = useLoad(() => api<AuditPage>(`/api/kid/audit?page=${page}`), [page])
  const btn =
    "h-11 flex-1 rounded-lg border border-input bg-card px-4 text-base transition-colors duration-150 hover:bg-muted disabled:opacity-40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"

  return (
    <div className="flex flex-col gap-5">
      {d.error && !d.data ? (
        <p role="alert" className={CARD}>
          Chưa xem được lúc này. Em hãy mở lại từ biểu tượng OGK ở góc màn hình
          nhé.
        </p>
      ) : !d.data ? (
        <p role="status">Đang tải…</p>
      ) : d.data.items.length === 0 ? (
        <p className={CARD}>
          Chưa có luật nào thay đổi. Khi có, em sẽ thấy ở đây.
        </p>
      ) : (
        <div className="flex flex-col gap-3">
          <ul className="divide-y rounded-xl border bg-card">
            {d.data.items.map((it, i) => (
              <li
                key={`${it.ts}-${i}`}
                className="flex items-baseline justify-between gap-4 px-5 py-4"
              >
                <span className="min-w-0 break-words">{kidSentence(it)}</span>
                <span className="shrink-0 text-sm text-muted-foreground tabular-nums">
                  {formatVnDate(it.ts)}
                </span>
              </li>
            ))}
          </ul>
          <div className="flex gap-3">
            <button
              type="button"
              className={btn}
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
            >
              Trước
            </button>
            <button
              type="button"
              className={btn}
              disabled={!d.data.has_more}
              onClick={() => setPage(page + 1)}
            >
              Sau
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
