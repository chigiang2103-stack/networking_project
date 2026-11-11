"use client"

import { useState } from "react"
import { FadeIn } from "@/components/fade-in"
import { useLoad } from "@/hooks/use-load"
import { api } from "@/lib/api"
import { kidSentence } from "@/lib/audit"
import { formatVnDate } from "@/lib/time"
import type { AuditPage } from "@/lib/types"

export default function KidRulesPage() {
  const [page, setPage] = useState(1)
  const d = useLoad(() => api<AuditPage>(`/api/kid/audit?page=${page}`), [page])
  const btn = "min-h-14 flex-1 rounded-2xl border-2 border-orange-500 bg-white px-4 text-lg font-bold text-stone-900 disabled:opacity-40 focus-visible:ring-4 focus-visible:ring-orange-500 focus-visible:outline-none dark:bg-stone-800 dark:text-amber-50"

  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-3xl font-extrabold">Luật nào đã thay đổi</h1>
      {d.error && !d.data ? (
        <div role="alert" className="rounded-3xl border-2 border-orange-300 bg-orange-50 p-5 dark:bg-stone-800">
          <p className="font-bold">Chưa xem được lúc này. Em hãy mở lại từ biểu tượng OGK ở góc màn hình nhé.</p>
        </div>
      ) : !d.data ? (
        <p role="status">Đang tải…</p>
      ) : d.data.items.length === 0 ? (
        <p className="rounded-3xl border-2 border-dashed border-amber-300 p-6 text-center">Chưa có luật nào thay đổi. Khi có, em sẽ thấy ở đây.</p>
      ) : (
        <FadeIn key={page} className="flex flex-col gap-3">
          <ul className="flex flex-col gap-3">
            {d.data.items.map((it, i) => (
              <li key={`${it.ts}-${i}`} className="kid-in rounded-3xl border-2 border-amber-200 bg-white p-4 dark:border-stone-700 dark:bg-stone-800">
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
        </FadeIn>
      )}
    </div>
  )
}
