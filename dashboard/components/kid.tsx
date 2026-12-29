"use client"

import { useState } from "react"
import Link from "next/link"
import { Check, Globe, Send } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { useLoad } from "@/hooks/use-load"
import { api, ApiError, errText, send } from "@/lib/api"
import { normalizeDomain } from "@/lib/domain"
import { kidFont } from "@/lib/kid-font"
import { formatVnDate } from "@/lib/time"
import type { KidMe, KidRequest, Task } from "@/lib/types"
import { cn } from "@/lib/utils"

export const CARD = "rounded-xl border bg-card p-5"
const BTN =
  "inline-flex h-12 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-base font-medium text-primary-foreground transition-[background-color,transform] duration-150 hover:bg-primary/85 active:scale-[0.98] focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none disabled:opacity-50"
const FIELD =
  "h-12 w-full rounded-lg border border-input bg-card px-4 text-base placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"

/** Cú Ốc, the OGK owl: stands at "now" on the child's strip, asleep when the computer rests.
 *  Without `asleep` it follows the theme: awake in Sáng, asleep in Tối (the motion is in globals.css). */
export function Mascot({
  asleep,
  className,
}: {
  asleep?: boolean
  className?: string
}) {
  return (
    <svg
      viewBox="0 0 96 96"
      aria-hidden
      data-owl={asleep === undefined ? "auto" : asleep ? "asleep" : "awake"}
      className={cn("overflow-visible", className)}
    >
      <path d="M20 40 24 10 42 26ZM76 40 72 10 54 26Z" fill="#7a5236" />
      <ellipse cx="48" cy="56" rx="32" ry="34" fill="#8f6344" />
      <path
        d="M17 58c-3 12 1 22 9 28 2-10 1-20-9-28ZM79 58c3 12-1 22-9 28-2-10-1-20 9-28Z"
        fill="#7a5236"
      />
      <ellipse cx="48" cy="70" rx="18" ry="18" fill="#f0dcc2" />
      <circle cx="35" cy="44" r="13" fill="#fff" />
      <circle cx="61" cy="44" r="13" fill="#fff" />
      <g className="owl-open">
        <circle cx="37" cy="45" r="6" fill="#2b1d12" />
        <circle cx="59" cy="45" r="6" fill="#2b1d12" />
        <circle cx="39" cy="43" r="2" fill="#fff" />
        <circle cx="61" cy="43" r="2" fill="#fff" />
      </g>
      <path
        className="owl-shut"
        d="M28 45q7 6 14 0M54 45q7 6 14 0"
        fill="none"
        stroke="#2b1d12"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <path
        className="owl-z"
        d="M80 12h8l-8 10h8M92-4h6l-6 7h6"
        fill="none"
        stroke="#8d9bc4"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M43 53h10l-5 9Z" fill="#e39a2d" />
      <path
        d="M38 90v5M44 90v5M52 90v5M58 90v5"
        stroke="#e39a2d"
        strokeWidth="4"
        strokeLinecap="round"
      />
    </svg>
  )
}

export function Reopen() {
  return (
    <div
      role="alert"
      className={cn(CARD, "flex flex-col items-center gap-3 text-center")}
    >
      <Mascot className="size-20" />
      <p className="font-kid text-xl font-semibold">
        Em mở lại từ biểu tượng OGK ở góc màn hình nhé
      </p>
      <p className="text-muted-foreground">
        Đường dẫn này đã hết hạn hoặc đã dùng rồi.
      </p>
    </div>
  )
}

/** NĐ 13/2023: the child (7+) is told what OGK does and says yes; the first yes is recorded. */
export function ConsentCard({
  nickname,
  onDone,
}: {
  nickname: string
  onDone: () => void
}) {
  const [busy, setBusy] = useState(false)
  async function agree() {
    setBusy(true)
    try {
      await send("/api/kid/consent", "POST")
      toast.success(`Cảm ơn ${nickname}`)
      onDone()
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <section aria-labelledby="consent-h" className={CARD}>
      <h2 id="consent-h" className="font-kid text-xl font-semibold">
        {nickname} ơi, OGK kể em nghe nhé
      </h2>
      <ul className="mt-3 flex flex-col gap-2 text-sm">
        {[
          "Giúp em dùng máy vừa đủ giờ",
          "Ghi tên ứng dụng và trang web em mở",
          "Ghi nhiệm vụ bố mẹ giao và lúc em báo làm xong",
          "Không ghi em gõ gì, không chụp màn hình",
          "Em và bố mẹ xem cùng một thông tin",
          "Em xin thêm giờ, báo chặn nhầm ở đây",
        ].map((t) => (
          <li key={t} className="flex gap-2">
            <Check
              className="mt-0.5 size-4 shrink-0 text-muted-foreground"
              aria-hidden
            />
            {t}
          </li>
        ))}
      </ul>
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
        <button type="button" onClick={agree} disabled={busy} className={BTN}>
          <Check className="size-4" aria-hidden />{" "}
          {busy ? "Đang gửi…" : "Em đã hiểu và đồng ý"}
        </button>
        <Link
          href="/kid/quyen-rieng-tu"
          className="text-sm underline underline-offset-4"
        >
          Đọc kỹ hơn
        </Link>
      </div>
    </section>
  )
}

const MINUTES = [15, 30, 45]
const REASONS = [
  "Em làm nốt bài tập",
  "Em học nhóm với bạn",
  "Em đọc nốt bài",
  "Em chơi nốt ván game",
]

function Chip({
  on,
  onClick,
  small,
  children,
}: {
  on: boolean
  onClick: () => void
  small?: boolean
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={cn(
        "rounded-lg border transition-colors duration-150 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
        small ? "min-h-10 px-3 text-sm" : "min-h-11 px-4 text-base font-medium",
        on
          ? "border-transparent bg-primary text-primary-foreground"
          : "border-input bg-card hover:bg-muted"
      )}
    >
      {children}
    </button>
  )
}

function KidDialog({
  open,
  onOpenChange,
  title,
  hint,
  children,
}: {
  open: boolean
  onOpenChange: (o: boolean) => void
  title: string
  hint: string
  children: React.ReactNode
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className={cn(kidFont.variable, "text-base")}>
        <DialogHeader>
          <DialogTitle className="font-kid text-xl">{title}</DialogTitle>
          <DialogDescription className="text-base text-muted-foreground">
            {hint}
          </DialogDescription>
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  )
}

async function ask(body: object, onSent: () => void): Promise<string | null> {
  try {
    await send("/api/kid/requests", "POST", body)
    toast.success("Đã gửi cho bố mẹ, em chờ chút nhé")
    onSent()
    return null
  } catch (e) {
    return e instanceof ApiError && e.status === 422
      ? "Em kiểm tra lại giúp nhé"
      : errText(e)
  }
}

/** "Xin thêm giờ": minutes, a reason bố mẹ can read (ready-made ones for young children), send. */
export function AskTimeForm({
  disabled,
  onSent,
}: {
  disabled: boolean
  onSent: () => void
}) {
  const [minutes, setMinutes] = useState(15)
  const [reason, setReason] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={async (e) => {
        e.preventDefault()
        if (!reason.trim()) return setErr("Em viết lý do để bố mẹ hiểu nhé")
        setBusy(true)
        const problem = await ask(
          { type: "more_time", minutes, subject: reason.trim() },
          onSent
        )
        setErr(problem)
        if (!problem) setReason("")
        setBusy(false)
      }}
    >
      <fieldset>
        <legend className="sr-only">Em cần thêm bao nhiêu phút</legend>
        <div className="flex flex-wrap gap-2">
          {MINUTES.map((m) => (
            <Chip key={m} on={minutes === m} onClick={() => setMinutes(m)}>
              {m} phút
            </Chip>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="sr-only">Lý do có sẵn</legend>
        <div className="flex flex-wrap gap-2">
          {REASONS.map((r) => (
            <Chip key={r} small on={reason === r} onClick={() => setReason(r)}>
              {r}
            </Chip>
          ))}
        </div>
      </fieldset>
      <label htmlFor="reason" className="sr-only">
        Lý do gửi bố mẹ
      </label>
      <input
        id="reason"
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        maxLength={200}
        placeholder="Lý do gửi bố mẹ…"
        className={FIELD}
      />
      {err && (
        <p role="alert" className="text-sm font-medium text-destructive">
          {err}
        </p>
      )}
      <button type="submit" disabled={busy || disabled} className={BTN}>
        <Send className="size-4" aria-hidden />{" "}
        {busy ? "Đang gửi…" : `Xin thêm ${minutes} phút`}
      </button>
    </form>
  )
}

/** "Trang bị chặn nhầm?": a domain bố mẹ can unblock. */
export function WrongBlockButton({
  disabled,
  onSent,
}: {
  disabled: boolean
  onSent: () => void
}) {
  const [open, setOpen] = useState(false)
  const [site, setSite] = useState("")
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  return (
    <>
      <button
        type="button"
        disabled={disabled}
        onClick={() => (setErr(null), setOpen(true))}
        className="inline-flex min-h-10 items-center gap-2 self-start text-sm underline underline-offset-4 disabled:opacity-50"
      >
        <Globe className="size-4" strokeWidth={1.75} aria-hidden /> Trang bị
        chặn nhầm?
      </button>
      <KidDialog
        open={open}
        onOpenChange={setOpen}
        title="Trang bị chặn nhầm?"
        hint="Em gõ tên trang, ví dụ ten-trang.vn. Bố mẹ xem rồi quyết định."
      >
        <form
          className="flex flex-col gap-4"
          onSubmit={async (e) => {
            e.preventDefault()
            const d = normalizeDomain(site)
            if (!d.ok) return setErr(d.error)
            setBusy(true)
            const problem = await ask(
              { type: "wrong_block", subject: d.value },
              onSent
            )
            setErr(problem)
            if (!problem) {
              setSite("")
              setOpen(false)
            }
            setBusy(false)
          }}
        >
          <label htmlFor="site" className="text-sm font-medium">
            Tên trang
          </label>
          <input
            id="site"
            value={site}
            onChange={(e) => setSite(e.target.value)}
            inputMode="url"
            autoCapitalize="none"
            autoComplete="off"
            placeholder="ten-trang.vn"
            className={FIELD}
          />
          {err && (
            <p role="alert" className="font-medium text-destructive">
              {err}
            </p>
          )}
          <button type="submit" disabled={busy} className={BTN}>
            <Send className="size-4" aria-hidden />{" "}
            {busy ? "Đang gửi…" : "Gửi cho bố mẹ"}
          </button>
        </form>
      </KidDialog>
    </>
  )
}

const STATUS: Record<string, [string, string]> = {
  pending: ["Đang chờ bố mẹ", "bg-sun-soft text-foreground"],
  approved: ["Bố mẹ đồng ý", "bg-primary text-primary-foreground"],
  denied: ["Bố mẹ chưa đồng ý", "bg-muted text-muted-foreground"],
}

export function MyRequests({
  items,
  bare,
}: {
  items: KidRequest[]
  bare?: boolean
}) {
  return (
    <section aria-labelledby="req-h" className={bare ? "" : CARD}>
      <h2 id="req-h" className={cn("text-base font-semibold")}>
        Em đã xin
      </h2>
      {items.length === 0 ? (
        <p className="mt-2 text-muted-foreground">
          Khi em xin thêm giờ, câu trả lời của bố mẹ sẽ hiện ở đây.
        </p>
      ) : (
        <ul className="mt-3 flex flex-col divide-y">
          {items.slice(0, bare ? 3 : 5).map((r) => {
            const [label, tone] = STATUS[r.status] ?? [r.status, "bg-muted"]
            return (
              <li key={r.id} className="flex flex-col gap-1.5 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium">
                    {r.type === "more_time"
                      ? `Thêm ${r.minutes} phút`
                      : `Mở trang ${r.subject}`}
                  </p>
                  <span
                    className={cn(
                      "rounded-sm px-2 py-0.5 text-xs font-medium",
                      tone
                    )}
                  >
                    {label}
                  </span>
                </div>
                {r.type === "more_time" && r.subject !== "screen_time" && (
                  <p className="text-muted-foreground">
                    &ldquo;{r.subject}&rdquo;, ngày {formatVnDate(r.created_at)}
                  </p>
                )}
                {r.reply && (
                  <p className="rounded-lg bg-muted px-3 py-2 text-sm">
                    Bố mẹ nhắn: {r.reply}
                  </p>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

function MyTask({ t, reload }: { t: Task; reload: () => void }) {
  const [busy, setBusy] = useState(false)
  async function done() {
    setBusy(true) // stays on after a success: the new list turns the button into "Chờ bố mẹ xem"
    try {
      await send(`/api/kid/tasks/${t.id}/done`, "POST")
      toast.success("Đã báo bố mẹ, em chờ chút nhé")
    } catch (e) {
      toast.error(
        e instanceof ApiError && e.status === 404
          ? "Bố mẹ đã xóa nhiệm vụ này rồi"
          : errText(e)
      )
      setBusy(false)
    }
    reload()
  }
  return (
    <li className="flex flex-col gap-2 py-3">
      <p id={`task-${t.id}`} className="font-medium break-words">
        {t.title}
      </p>
      {t.status === "open" ? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm text-muted-foreground">
            Thưởng {t.minutes} phút
          </span>
          <Button
            variant="outline"
            disabled={busy}
            onClick={done}
            aria-describedby={`task-${t.id}`}
          >
            <Check aria-hidden /> {busy ? "Đang gửi…" : "Em làm xong rồi"}
          </Button>
        </div>
      ) : (
        <span
          className={cn(
            "self-start rounded-sm px-2 py-0.5 text-xs font-medium",
            STATUS[t.status === "done" ? "pending" : "approved"][1]
          )}
        >
          {t.status === "done"
            ? "Chờ bố mẹ xem"
            : `Đã được thưởng ${t.minutes} phút`}
        </span>
      )}
    </li>
  )
}

/** The child only reports a task as done: the minutes come from bố mẹ. */
export function MyTasks({
  items,
  reload,
}: {
  items: Task[]
  reload: () => void
}) {
  return (
    <section aria-labelledby="task-h" className={CARD}>
      <h2 id="task-h" className="font-kid text-xl font-semibold">
        Nhiệm vụ được thưởng giờ
      </h2>
      <ul className="mt-2 -mb-2 flex flex-col divide-y">
        {items.map((t) => (
          // the status in the key gives a task bố mẹ send back a working button again
          <MyTask key={`${t.id}-${t.status}`} t={t} reload={reload} />
        ))}
      </ul>
    </section>
  )
}

/** On "OGK làm gì?": shows when the child said yes, or asks now. */
export function ConsentStatus() {
  const me = useLoad(() => api<KidMe>("/api/kid/me"), [])
  if (!me.data) return null
  return me.data.consent_at ? (
    <p className={cn(CARD, "flex items-center gap-3")}>
      <Check className="size-4 shrink-0" aria-hidden /> Em đã đọc và đồng ý ngày{" "}
      {formatVnDate(me.data.consent_at)}. Em xem lại trang này bất cứ lúc nào.
    </p>
  ) : (
    <ConsentCard nickname={me.data.nickname} onDone={me.reload} />
  )
}
