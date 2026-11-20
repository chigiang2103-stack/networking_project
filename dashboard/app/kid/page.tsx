"use client"

import { Suspense, useEffect, useRef, useState } from "react"
import { useRouter, useSearchParams } from "next/navigation"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"
import { Ban, Globe, Smartphone } from "lucide-react"
import { SlotBars } from "@/components/day-ribbon"
import { AskButtons, CARD, ConsentCard, Mascot, MyRequests, Reopen, TimeRing } from "@/components/kid"
import { UsageChart } from "@/components/usage-chart"
import { useLoad } from "@/hooks/use-load"
import { api, ApiError, send } from "@/lib/api"
import { vnSlot } from "@/lib/schedule"
import { formatSeconds } from "@/lib/time"
import type { KidMe, KidRequest, Report } from "@/lib/types"
import { cn } from "@/lib/utils"

const WEEKDAY = ["Thứ hai", "Thứ ba", "Thứ tư", "Thứ năm", "Thứ sáu", "Thứ bảy", "Chủ nhật"]

const kidApi = <T,>(path: string) =>
  api<T>(path).catch((e) => {
    throw e instanceof ApiError && e.status === 401 ? new ApiError(401, "REOPEN") : e
  })

function Names({ title, icon: Icon, rows }: { title: string; icon: typeof Globe; rows: { name: string; value: string }[] }) {
  return (
    <section className={CARD} aria-label={title}>
      <h3 className="flex items-center gap-2 font-kid text-xl font-bold">
        <Icon className="size-6 text-kid-grape" aria-hidden /> {title}
      </h3>
      {rows.length === 0 ? (
        <p className="mt-2 text-kid-muted">Chưa có gì cả.</p>
      ) : (
        <ul className="mt-2 divide-y-2 divide-kid-line">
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

/** "Hôm nay em đã dùng gì": the same numbers Bố/Mẹ see (NT5). */
function Usage() {
  const [tab, setTab] = useState<"today" | "week">("today")
  const rep = useLoad(() => kidApi<Report>(`/api/kid/${tab}`), [tab])
  return (
    <section aria-labelledby="use-h" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="use-h" className="font-kid text-2xl font-bold">
          Em đã dùng gì
        </h2>
        <div role="group" aria-label="Chọn khoảng thời gian" className="flex gap-1 rounded-full border-2 border-kid-line bg-kid-card p-1">
          {(["today", "week"] as const).map((t) => (
            <button
              key={t}
              type="button"
              aria-pressed={tab === t}
              onClick={() => setTab(t)}
              className={cn("min-h-11 rounded-full px-5 text-base font-bold focus-visible:ring-4 focus-visible:ring-kid-grape/40 focus-visible:outline-none", tab === t ? "bg-kid-ink text-kid-card" : "text-kid-muted")}
            >
              {t === "today" ? "Hôm nay" : "Tuần này"}
            </button>
          ))}
        </div>
      </div>
      {rep.error && !rep.data ? (
        <p role="alert" className={CARD}>
          Chưa xem được lúc này. Em thử lại sau nhé.
        </p>
      ) : !rep.data ? (
        <p role="status">Đang tải…</p>
      ) : (
        <>
          {tab === "week" && (
            <section className={CARD}>
              <h3 className="mb-2 font-kid text-xl font-bold">Số phút em dùng máy mỗi ngày</h3>
              <UsageChart days={rep.data.days} large />
            </section>
          )}
          <Names title="Ứng dụng em dùng nhiều" icon={Smartphone} rows={rep.data.top_apps.map((a) => ({ name: a.subject, value: formatSeconds(a.duration_sec) }))} />
          <Names title="Trang web em vào nhiều" icon={Globe} rows={rep.data.top_domains.map((d) => ({ name: d.subject, value: `${d.count} lần` }))} />
          <section className={CARD}>
            <h3 className="flex items-center gap-2 font-kid text-xl font-bold">
              <Ban className="size-6 text-kid-grape" aria-hidden /> Bị chặn
            </h3>
            <p className="mt-2">
              {rep.data.blocked.apps} lần ứng dụng, {rep.data.blocked.domains} lần trang web
            </p>
          </section>
        </>
      )}
    </section>
  )
}

function Home() {
  const me = useLoad(() => kidApi<KidMe>("/api/kid/me"), [])
  const reqs = useLoad(() => kidApi<KidRequest[]>("/api/kid/requests"), [])
  const head = useRef<HTMLDivElement>(null)
  const [{ day, slot }] = useState(() => vnSlot(new Date()))
  const reloadMe = me.reload
  const reloadReqs = reqs.reload

  useEffect(() => {
    // Bố/Mẹ answer from their phone: check every 30 s so the reply shows up without a refresh
    const t = setInterval(() => {
      reloadMe()
      reloadReqs()
    }, 30_000)
    return () => clearInterval(t)
  }, [reloadMe, reloadReqs])

  useGSAP(
    () => {
      if (!me.data || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
      gsap.from(".mascot", { y: 14, rotate: -8, opacity: 0, duration: 0.6, ease: "back.out(2.2)" })
    },
    { scope: head, dependencies: [!!me.data] },
  )

  if (me.error === "REOPEN") return <Reopen />
  if (!me.data) return me.error ? <p role="alert" className={CARD}>Chưa xem được lúc này. Em thử lại sau nhé.</p> : <p role="status">Đang mở…</p>
  const k = me.data

  return (
    <div className="flex flex-col gap-6">
      <div ref={head} className="flex items-center gap-4">
        <Mascot className="size-20 shrink-0" />
        <div>
          <h1 className="font-kid text-4xl leading-tight font-extrabold">Xin chào, {k.nickname}!</h1>
          <p className="text-kid-muted">{WEEKDAY[day]}, hôm nay em thế nào?</p>
        </div>
      </div>

      {!k.consent_at && <ConsentCard nickname={k.nickname} onDone={me.reload} />}

      <section aria-labelledby="time-h" className={cn(CARD, "flex flex-col gap-5")}>
        <h2 id="time-h" className="sr-only">
          Thời gian dùng máy hôm nay
        </h2>
        <TimeRing usedSec={k.used_sec} limitSec={k.limit_sec} />
        <p className="text-center">
          Em đã dùng <strong>{formatSeconds(k.used_sec)}</strong>
          {k.limit_sec != null ? <> trong {formatSeconds(k.limit_sec)}. OGK nhắc em trước 10 phút để em kịp lưu bài.</> : "."}
        </p>
        <div>
          <p className="mb-2 font-semibold">Giờ được dùng máy hôm nay</p>
          <SlotBars row={k.schedule_today} current={slot} className="h-12" />
          <div aria-hidden className="mt-4 flex justify-between text-sm text-kid-muted">
            <span>Nửa đêm</span>
            <span>Sáng</span>
            <span>Trưa</span>
            <span>Tối</span>
            <span>Nửa đêm</span>
          </div>
          <p className="mt-2 font-semibold">{k.schedule_today[slot] === "1" ? "Bây giờ em được dùng máy." : "Bây giờ là giờ nghỉ, chưa dùng máy được."}</p>
        </div>
      </section>

      <AskButtons disabled={!k.has_device} onSent={reqs.reload} />
      {!k.has_device && <p className="text-kid-muted">Máy của em chưa được ghép đôi với Bố/Mẹ nên chưa gửi yêu cầu được.</p>}
      {reqs.data && <MyRequests items={reqs.data} />}

      <Usage />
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
  return <Home />
}

export default function KidPage() {
  return (
    <Suspense fallback={<p role="status">Đang mở…</p>}>
      <Entry />
    </Suspense>
  )
}
