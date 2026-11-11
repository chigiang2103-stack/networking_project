"use client"

import { Suspense, useEffect, useRef, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import { Ban, Globe, Smartphone } from "lucide-react"
import { FadeIn } from "@/components/fade-in"
import { UsageChart } from "@/components/usage-chart"
import { useLoad } from "@/hooks/use-load"
import { api, ApiError, send } from "@/lib/api"
import { formatSeconds } from "@/lib/time"
import type { Report } from "@/lib/types"
import { cn } from "@/lib/utils"

const CARD = "kid-in rounded-3xl border-2 border-amber-200 bg-white p-5 dark:border-stone-700 dark:bg-stone-800"

function Reopen() {
  return (
    <div role="alert" className="rounded-3xl border-2 border-orange-300 bg-orange-50 p-6 text-center dark:bg-stone-800">
      <p className="text-2xl font-bold">Em hãy mở lại từ biểu tượng OGK ở góc màn hình nhé</p>
      <p className="mt-2">Đường dẫn này đã hết hạn hoặc đã dùng rồi.</p>
    </div>
  )
}

function Names({ title, icon: Icon, rows }: { title: string; icon: typeof Globe; rows: { name: string; value: string }[] }) {
  return (
    <section className={CARD} aria-label={title}>
      <h2 className="flex items-center gap-2 text-xl font-bold">
        <Icon className="size-6 text-orange-600" aria-hidden /> {title}
      </h2>
      {rows.length === 0 ? (
        <p className="mt-2">Chưa có gì cả.</p>
      ) : (
        <ul className="mt-2 divide-y divide-amber-100 dark:divide-stone-700">
          {rows.slice(0, 5).map((r) => (
            <li key={r.name} className="flex justify-between gap-3 py-2">
              <span className="break-all">{r.name}</span>
              <span className="shrink-0 font-semibold">{r.value}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Today() {
  const [tab, setTab] = useState<"today" | "week">("today")
  const rep = useLoad(
    () =>
      api<Report>(`/api/kid/${tab}`).catch((e) => {
        throw e instanceof ApiError && e.status === 401 ? new ApiError(401, "REOPEN") : e
      }),
    [tab],
  )

  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-3xl font-extrabold">Hôm nay em đã dùng gì</h1>
      <div role="group" aria-label="Chọn khoảng thời gian" className="flex gap-3">
        {(["today", "week"] as const).map((t) => (
          <button
            key={t}
            type="button"
            aria-pressed={tab === t}
            onClick={() => setTab(t)}
            className={cn("min-h-14 flex-1 rounded-2xl border-2 text-lg font-bold focus-visible:ring-4 focus-visible:ring-orange-500 focus-visible:outline-none", tab === t ? "border-orange-500 bg-orange-500 text-white" : "border-amber-300 bg-white text-stone-900 dark:bg-stone-800 dark:text-amber-50")}
          >
            {t === "today" ? "Hôm nay" : "Tuần này"}
          </button>
        ))}
      </div>
      {rep.error === "REOPEN" ? (
        <Reopen />
      ) : rep.loading && !rep.data ? (
        <p role="status">Đang tải…</p>
      ) : rep.error && !rep.data ? (
        <div role="alert" className="rounded-3xl border-2 border-orange-300 bg-orange-50 p-5 dark:bg-stone-800">
          <p className="font-bold">Chưa xem được lúc này. Em thử lại nhé!</p>
          <button type="button" onClick={rep.reload} className="mt-3 min-h-14 rounded-2xl bg-orange-500 px-6 font-bold text-white">
            Thử lại
          </button>
        </div>
      ) : rep.data ? (
        <FadeIn key={tab} className="flex flex-col gap-5">
          <section className={CARD}>
            {tab === "today" ? (
              <>
                <p className="flex items-center gap-2 text-lg">
                  <Smartphone className="size-6 text-orange-600" aria-hidden /> Em đã dùng máy
                </p>
                <p className="text-5xl font-extrabold">{formatSeconds(rep.data.days[0]?.used_sec ?? 0)}</p>
              </>
            ) : (
              <>
                <p className="mb-2 text-xl font-bold">Số phút em dùng máy mỗi ngày</p>
                <UsageChart days={rep.data.days} large />
              </>
            )}
          </section>
          <Names title="Ứng dụng em dùng nhiều" icon={Smartphone} rows={rep.data.top_apps.map((a) => ({ name: a.subject, value: formatSeconds(a.duration_sec) }))} />
          <Names title="Trang web em vào nhiều" icon={Globe} rows={rep.data.top_domains.map((d) => ({ name: d.subject, value: `${d.count} lần` }))} />
          <section className={CARD}>
            <h2 className="flex items-center gap-2 text-xl font-bold">
              <Ban className="size-6 text-orange-600" aria-hidden /> Bị chặn
            </h2>
            <p className="mt-2">
              {rep.data.blocked.apps} lần ứng dụng, {rep.data.blocked.domains} lần trang web
            </p>
          </section>
        </FadeIn>
      ) : null}
    </div>
  )
}

function Entry() {
  const router = useRouter()
  const token = useSearchParams().get("t")
  const [expired, setExpired] = useState(false)
  const used = useRef<string | null>(null) // one-time token: strict mode runs effects twice

  useEffect(() => {
    if (!token || used.current === token) return
    used.current = token
    send("/api/kid/session", "POST", { token }).then(
      () => router.replace("/kid"),
      () => setExpired(true),
    )
  }, [token, router])

  if (expired) return <Reopen />
  if (token) return <p role="status">Đang mở…</p>
  return <Today />
}

export default function KidPage() {
  return (
    <Suspense fallback={<p role="status">Đang mở…</p>}>
      <Entry />
    </Suspense>
  )
}
