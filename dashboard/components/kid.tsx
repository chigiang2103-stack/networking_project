"use client"

import { useRef, useState } from "react"
import Link from "next/link"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"
import { Check, Clock3, Globe, Hourglass, Send } from "lucide-react"
import { toast } from "sonner"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { useLoad } from "@/hooks/use-load"
import { api, ApiError, errText, send } from "@/lib/api"
import { normalizeDomain } from "@/lib/domain"
import { kidFont } from "@/lib/kid-font"
import { formatVnDate } from "@/lib/time"
import type { KidMe, KidRequest } from "@/lib/types"
import { cn } from "@/lib/utils"

export const CARD = "rounded-[28px] border-2 border-kid-line bg-kid-card p-5 sm:p-6"
export const BIG_BTN =
  "inline-flex min-h-16 items-center justify-center gap-2.5 rounded-[22px] px-6 text-lg font-bold transition-transform active:scale-[0.97] focus-visible:ring-4 focus-visible:ring-kid-grape/40 focus-visible:outline-none disabled:opacity-50"
const reduced = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches

/** Cú Ốc, the OGK owl: a friendly face, nothing more. */
export function Mascot({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 96 96" aria-hidden className={cn("mascot", className)}>
      <ellipse cx="48" cy="58" rx="34" ry="32" fill="var(--kid-grape)" />
      <path d="M22 34 L28 14 L38 30 Z M74 34 L68 14 L58 30 Z" fill="var(--kid-grape)" />
      <ellipse cx="48" cy="66" rx="20" ry="18" fill="var(--kid-card)" opacity="0.9" />
      <circle cx="35" cy="44" r="12" fill="#fff" />
      <circle cx="61" cy="44" r="12" fill="#fff" />
      <g className="mascot-eyes">
        <circle cx="36" cy="45" r="5.5" fill="#10263b" />
        <circle cx="60" cy="45" r="5.5" fill="#10263b" />
        <circle cx="38" cy="43" r="1.8" fill="#fff" />
        <circle cx="62" cy="43" r="1.8" fill="#fff" />
      </g>
      <path d="M44 54 L52 54 L48 61 Z" fill="var(--kid-sun)" />
      <path d="M40 88 l-4 6 M48 89 v6 M56 88 l4 6" stroke="var(--kid-sun)" strokeWidth="3" strokeLinecap="round" />
    </svg>
  )
}

/** Time left today as a ring that empties; the page's one load animation (ring fills, owl hops). */
export function TimeRing({ usedSec, limitSec }: { usedSec: number; limitSec: number | null }) {
  const ref = useRef<HTMLDivElement>(null)
  const R = 88
  const C = 2 * Math.PI * R
  const left = limitSec == null ? null : Math.max(0, limitSec - usedSec)
  const frac = left == null ? 1 : limitSec! > 0 ? left / limitSec! : 0
  const color = left == null || left > 600 ? "var(--kid-leaf)" : left > 0 ? "var(--kid-sun)" : "var(--kid-coral)"
  useGSAP(
    () => {
      if (reduced()) return
      gsap.from(".ring-fill", { strokeDashoffset: C, duration: 1.2, ease: "power3.out" })
      gsap.from(".ring-text", { scale: 0.85, opacity: 0, duration: 0.5, delay: 0.3, ease: "back.out(2)" })
    },
    { scope: ref, dependencies: [frac] },
  )
  const leftMin = left == null ? 0 : Math.floor(left / 60)
  return (
    <div ref={ref} className="relative mx-auto aspect-square w-full max-w-60">
      <svg viewBox="0 0 200 200" className="size-full -rotate-90" aria-hidden>
        <circle cx="100" cy="100" r={R} fill="none" stroke="var(--kid-line)" strokeWidth="18" />
        <circle className="ring-fill" cx="100" cy="100" r={R} fill="none" stroke={color} strokeWidth="18" strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - frac)} />
      </svg>
      <div className="ring-text absolute inset-0 flex flex-col items-center justify-center text-center" role="status">
        {left == null ? (
          <>
            <p className="font-kid text-4xl leading-none font-bold">Thoải mái</p>
            <p className="mt-1 px-8 text-base text-kid-muted">hôm nay Bố/Mẹ bỏ giới hạn giờ</p>
          </>
        ) : left === 0 ? (
          <>
            <p className="font-kid text-4xl leading-none font-bold">Hết giờ</p>
            <p className="mt-1 text-base text-kid-muted">mai mình chơi tiếp nhé</p>
          </>
        ) : leftMin >= 60 ? (
          <>
            <p className="font-kid text-5xl leading-none font-bold">{Math.floor(leftMin / 60)} giờ</p>
            <p className="font-kid text-2xl font-semibold">{leftMin % 60 ? `${leftMin % 60} phút` : ""}</p>
            <p className="text-base text-kid-muted">còn lại hôm nay</p>
          </>
        ) : (
          <>
            <p className="font-kid text-7xl leading-none font-bold">{Math.max(1, leftMin)}</p>
            <p className="text-lg text-kid-muted">phút còn lại</p>
          </>
        )}
      </div>
    </div>
  )
}

export function Reopen() {
  return (
    <div role="alert" className={cn(CARD, "flex flex-col items-center gap-3 text-center")}>
      <Mascot className="size-20" />
      <p className="font-kid text-2xl font-bold">Em mở lại từ biểu tượng OGK ở góc màn hình nhé</p>
      <p className="text-kid-muted">Đường dẫn này đã hết hạn hoặc đã dùng rồi.</p>
    </div>
  )
}

/** NĐ 13/2023: the child (7+) is told what OGK does and says yes; the first yes is recorded. */
export function ConsentCard({ nickname, onDone }: { nickname: string; onDone: () => void }) {
  const [busy, setBusy] = useState(false)
  async function agree() {
    setBusy(true)
    try {
      await send("/api/kid/consent", "POST")
      toast.success(`Cảm ơn ${nickname}!`)
      onDone()
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <section aria-labelledby="consent-h" className={cn(CARD, "border-kid-grape")}>
      <h2 id="consent-h" className="font-kid text-2xl font-bold">
        {nickname} ơi, OGK kể em nghe nhé
      </h2>
      <ul className="mt-3 flex flex-col gap-2">
        {[
          "OGK giúp em dùng máy tính vừa đủ giờ mỗi ngày.",
          "OGK ghi tên ứng dụng và tên trang web em mở. OGK không ghi những gì em gõ, không chụp màn hình.",
          "Em và Bố/Mẹ xem được cùng một thông tin.",
          "Khi cần, em xin thêm giờ hoặc báo trang bị chặn nhầm ngay ở đây.",
        ].map((t) => (
          <li key={t} className="flex gap-3">
            <Check className="mt-1 size-5 shrink-0 text-kid-leaf" aria-hidden />
            {t}
          </li>
        ))}
      </ul>
      <div className="mt-5 flex flex-wrap items-center gap-4">
        <button type="button" onClick={agree} disabled={busy} className={cn(BIG_BTN, "bg-kid-grape text-kid-grape-ink")}>
          <Check className="size-6" aria-hidden /> {busy ? "Đang gửi…" : "Em đã hiểu và đồng ý"}
        </button>
        <Link href="/kid/quyen-rieng-tu" className="min-h-11 py-2 font-semibold underline underline-offset-4">
          Đọc kỹ hơn
        </Link>
      </div>
    </section>
  )
}

const MINUTES = [15, 30, 45]
const REASONS = ["Em làm nốt bài tập", "Em học nhóm với bạn", "Em đọc nốt bài", "Em chơi nốt ván game"]

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={cn(
        "min-h-12 rounded-full border-2 px-4 text-base font-semibold focus-visible:ring-4 focus-visible:ring-kid-grape/40 focus-visible:outline-none",
        on ? "border-kid-grape bg-kid-grape text-kid-grape-ink" : "border-kid-line bg-kid-card text-kid-ink",
      )}
    >
      {children}
    </button>
  )
}

function KidDialog({ open, onOpenChange, title, hint, children }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; hint: string; children: React.ReactNode }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className={cn(kidFont.variable, "rounded-[28px] border-2 border-kid-line bg-kid-card text-base text-kid-ink sm:max-w-md")}>
        <DialogHeader>
          <DialogTitle className="font-kid text-2xl font-bold">{title}</DialogTitle>
          <DialogDescription className="text-base text-kid-muted">{hint}</DialogDescription>
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  )
}

/** "Xin thêm giờ" and "Trang bị chặn nhầm?": the child's two ways to ask Bố/Mẹ. */
export function AskButtons({ disabled, onSent }: { disabled: boolean; onSent: () => void }) {
  const [which, setWhich] = useState<"time" | "site" | null>(null)
  const [minutes, setMinutes] = useState(15)
  const [reason, setReason] = useState("")
  const [site, setSite] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(body: object) {
    setBusy(true)
    setErr(null)
    try {
      await send("/api/kid/requests", "POST", body)
      toast.success("Đã gửi cho Bố/Mẹ! Em chờ chút nhé")
      setWhich(null)
      setReason("")
      setSite("")
      onSent()
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 422 ? "Em kiểm tra lại giúp nhé" : errText(e))
    } finally {
      setBusy(false)
    }
  }

  const open = (w: "time" | "site") => {
    setErr(null)
    setWhich(w)
  }
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2">
        <button type="button" disabled={disabled} onClick={() => open("time")} className={cn(BIG_BTN, "bg-kid-grape text-kid-grape-ink")}>
          <Hourglass className="size-6" aria-hidden /> Xin thêm giờ
        </button>
        <button type="button" disabled={disabled} onClick={() => open("site")} className={cn(BIG_BTN, "border-2 border-kid-line bg-kid-card text-kid-ink")}>
          <Globe className="size-6" aria-hidden /> Trang bị chặn nhầm?
        </button>
      </div>

      <KidDialog open={which === "time"} onOpenChange={(o) => !o && setWhich(null)} title="Xin thêm giờ" hint="Bố/Mẹ đọc lý do của em rồi trả lời ngay trên máy.">
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (!reason.trim()) return setErr("Em viết lý do để Bố/Mẹ hiểu nhé")
            void submit({ type: "more_time", minutes, subject: reason.trim() })
          }}
        >
          <fieldset>
            <legend className="mb-2 font-semibold">Em cần thêm</legend>
            <div className="flex flex-wrap gap-2">
              {MINUTES.map((m) => (
                <Chip key={m} on={minutes === m} onClick={() => setMinutes(m)}>
                  +{m} phút
                </Chip>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="mb-2 font-semibold">Vì sao em cần?</legend>
            <div className="flex flex-wrap gap-2">
              {REASONS.map((r) => (
                <Chip key={r} on={reason === r} onClick={() => setReason(r)}>
                  {r}
                </Chip>
              ))}
            </div>
            <label htmlFor="reason" className="sr-only">
              Lý do của em
            </label>
            <textarea id="reason" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={200} rows={2} placeholder="Hoặc em tự viết ở đây…" className="mt-3 w-full rounded-2xl border-2 border-kid-line bg-kid-bg/50 p-3 text-base placeholder:text-kid-muted focus-visible:border-kid-grape focus-visible:outline-none" />
          </fieldset>
          {err && (
            <p role="alert" className="font-semibold text-kid-coral">
              {err}
            </p>
          )}
          <button type="submit" disabled={busy} className={cn(BIG_BTN, "bg-kid-grape text-kid-grape-ink")}>
            <Send className="size-5" aria-hidden /> {busy ? "Đang gửi…" : `Gửi: xin thêm ${minutes} phút`}
          </button>
        </form>
      </KidDialog>

      <KidDialog open={which === "site"} onOpenChange={(o) => !o && setWhich(null)} title="Trang bị chặn nhầm?" hint="Em gõ tên trang, ví dụ ten-trang.vn. Bố/Mẹ xem rồi quyết định.">
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            const d = normalizeDomain(site)
            if (!d.ok) return setErr(d.error)
            void submit({ type: "wrong_block", subject: d.value })
          }}
        >
          <label htmlFor="site" className="font-semibold">
            Tên trang
          </label>
          <input id="site" value={site} onChange={(e) => setSite(e.target.value)} inputMode="url" autoCapitalize="none" autoComplete="off" placeholder="ten-trang.vn" className="min-h-14 rounded-2xl border-2 border-kid-line bg-kid-bg/50 px-4 text-lg focus-visible:border-kid-grape focus-visible:outline-none" />
          {err && (
            <p role="alert" className="font-semibold text-kid-coral">
              {err}
            </p>
          )}
          <button type="submit" disabled={busy} className={cn(BIG_BTN, "bg-kid-grape text-kid-grape-ink")}>
            <Send className="size-5" aria-hidden /> {busy ? "Đang gửi…" : "Gửi cho Bố/Mẹ"}
          </button>
        </form>
      </KidDialog>
    </>
  )
}

const STATUS: Record<string, [string, string]> = {
  pending: ["Đang chờ Bố/Mẹ", "bg-kid-sun text-[#10263b]"],
  approved: ["Bố/Mẹ đồng ý", "bg-kid-leaf text-[#06231b]"],
  denied: ["Bố/Mẹ chưa đồng ý", "bg-kid-line text-kid-ink"],
}

export function MyRequests({ items }: { items: KidRequest[] }) {
  return (
    <section aria-labelledby="req-h" className={CARD}>
      <h2 id="req-h" className="flex items-center gap-2 font-kid text-2xl font-bold">
        <Clock3 className="size-6 text-kid-grape" aria-hidden /> Em đã xin
      </h2>
      {items.length === 0 ? (
        <p className="mt-2 text-kid-muted">Khi em xin thêm giờ, câu trả lời của Bố/Mẹ sẽ hiện ở đây.</p>
      ) : (
        <ul className="mt-3 flex flex-col divide-y-2 divide-kid-line">
          {items.slice(0, 5).map((r) => {
            const [label, tone] = STATUS[r.status] ?? [r.status, "bg-kid-line"]
            return (
              <li key={r.id} className="flex flex-col gap-1.5 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold">{r.type === "more_time" ? `Thêm ${r.minutes} phút` : `Mở trang ${r.subject}`}</p>
                  <span className={cn("rounded-full px-3 py-1 text-sm font-bold", tone)}>{label}</span>
                </div>
                {r.type === "more_time" && r.subject !== "screen_time" && <p className="text-kid-muted">&ldquo;{r.subject}&rdquo;, ngày {formatVnDate(r.created_at)}</p>}
                {r.reply && <p className="rounded-2xl bg-kid-bg px-4 py-2">Bố/Mẹ nhắn: {r.reply}</p>}
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

/** On "OGK làm gì?": shows when the child said yes, or asks now. */
export function ConsentStatus() {
  const me = useLoad(() => api<KidMe>("/api/kid/me"), [])
  if (!me.data) return null
  return me.data.consent_at ? (
    <p className={cn(CARD, "flex items-center gap-3")}>
      <Check className="size-6 shrink-0 text-kid-leaf" aria-hidden /> Em đã đọc và đồng ý ngày {formatVnDate(me.data.consent_at)}. Em xem lại trang này bất cứ lúc nào.
    </p>
  ) : (
    <ConsentCard nickname={me.data.nickname} onDone={me.reload} />
  )
}
