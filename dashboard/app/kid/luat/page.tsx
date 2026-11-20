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
  const btn = "min-h-14 flex-1 rounded-[22px] border-2 border-kid-line bg-kid-card px-4 text-lg font-bold disabled:opacity-40 focus-visible:ring-4 focus-visible:ring-kid-grape/40 focus-visible:outline-none"

  return (
    <div className="flex flex-col gap-5">
      <h1 className="font-kid text-4xl font-extrabold">Luật nào đã thay đổi</h1>
      <p className="-mt-3 text-kid-muted">Mỗi lần Bố/Mẹ đổi luật, em đều thấy ở đây.</p>
      {d.error && !d.data ? (
        <p role="alert" className={CARD}>
          Chưa xem được lúc này. Em hãy mở lại từ biểu tượng OGK ở góc màn hình nhé.
        </p>
      ) : !d.data ? (
        <p role="status">Đang tải…</p>
      ) : d.data.items.length === 0 ? (
        <p className="rounded-[28px] border-2 border-dashed border-kid-line p-6 text-center">Chưa có luật nào thay đổi. Khi có, em sẽ thấy ở đây.</p>
      ) : (
        <div className="flex flex-col gap-3">
          <ul className="flex flex-col gap-3">
            {d.data.items.map((it, i) => (
              <li key={`${it.ts}-${i}`} className="rounded-[22px] border-2 border-kid-line bg-kid-card p-4">
                {kidSentence(it)} ngày {formatVnDate(it.ts)}
              </li>
            ))}
          </ul>
          <div className="flex gap-3">
            <button type="button" className={btn} disabled={page <= 1} onClick={() => setPage(page - 1)}>
              Trước
            </button>
            <button type="button" className={btn} disabled={!d.data.has_more} onClick={() => setPage(page + 1)}>
              Sau
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
