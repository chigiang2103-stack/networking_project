"use client"

import { useState } from "react"
import Link from "next/link"
import { BookOpen, Check, Coffee, Infinity as NoLimit, Lock, LockOpen, ShieldCheck, Signature, SquareArrowOutUpRight, X } from "lucide-react"
import { toast } from "sonner"
import { errText, send } from "@/lib/api"
import { offlineNote } from "@/lib/commands"
import { groupStates } from "@/lib/groups"
import { matchPreset, PRESETS } from "@/lib/presets"
import { vnSlot } from "@/lib/schedule"
import { shortDuration } from "@/lib/time"
import type { Child, Device, KidRequest, Policy, Report } from "@/lib/types"
import { cn } from "@/lib/utils"

const WEEKDAY = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

/** Smooth curve through the points (Catmull-Rom as cubic Béziers). */
function smooth(pts: [number, number][]): string {
  let d = `M${pts[0][0]},${pts[0][1]}`
  for (let i = 0; i < pts.length - 1; i++) {
    const [p0, p1, p2, p3] = [pts[i - 1] ?? pts[i], pts[i], pts[i + 1], pts[i + 2] ?? pts[i + 1]]
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6]
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6]
    d += ` C${c1[0].toFixed(1)},${c1[1].toFixed(1)} ${c2[0].toFixed(1)},${c2[1].toFixed(1)} ${p2[0]},${p2[1].toFixed(1)}`
  }
  return d
}

export function WeekWave({ week }: { week: Report }) {
  const mins = week.days.map((d) => d.used_sec / 60)
  const max = Math.max(60, ...mins)
  const pts = mins.map((m, i) => [((i + 0.5) * 835) / 7, 168 - (m / max) * 128] as [number, number])
  const line = smooth(pts)
  const today = week.days.length - 1
  return (
    <div className="g-strip g-hide-under-drawer" aria-label="Thời gian dùng máy 7 ngày qua">
      <div className="g-vals">
        {week.days.map((d, i) => (
          <div key={d.day} style={{ animationDelay: `${1.26 + i * 0.058}s` }}>
            {shortDuration(d.used_sec)}
          </div>
        ))}
      </div>
      <svg className="g-wave" viewBox="0 0 835 200" preserveAspectRatio="none" aria-hidden>
        <defs>
          <linearGradient id="g-stroke" x1="0" x2="1">
            <stop offset="0" style={{ stopColor: "var(--ink)" }} stopOpacity=".9" />
            <stop offset="1" style={{ stopColor: "var(--g-accent)" }} />
          </linearGradient>
          <linearGradient id="g-fill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" style={{ stopColor: "var(--g-accent)" }} stopOpacity=".38" />
            <stop offset="1" style={{ stopColor: "var(--g-accent)" }} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path className="wipe" d={`${line} L${pts[today][0]},200 L${pts[0][0]},200 Z`} fill="url(#g-fill)" />
        <path className="draw" pathLength={1} d={line} fill="none" stroke="url(#g-stroke)" strokeWidth="10" opacity=".18" vectorEffect="non-scaling-stroke" />
        <path className="draw" pathLength={1} d={line} fill="none" stroke="url(#g-stroke)" strokeWidth="5" opacity=".3" vectorEffect="non-scaling-stroke" />
        <path className="draw" pathLength={1} d={line} fill="none" stroke="url(#g-stroke)" strokeWidth="2.4" vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="g-days">
        {week.days.map((d, i) => (
          <span key={d.day} className={cn(i === today && "on")}>
            {WEEKDAY[(new Date(`${d.day}T00:00:00Z`).getUTCDay() + 6) % 7]}
          </span>
        ))}
      </div>
      <table className="sr-only">
        <caption>Thời gian dùng máy 7 ngày qua</caption>
        <tbody>
          {week.days.map((d) => (
            <tr key={d.day}>
              <th scope="row">{d.day}</th>
              <td>{shortDuration(d.used_sec)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Hero({ child, policy, today }: { child: Child; policy: Policy; today: Report }) {
  const used = today.days.at(-1)?.used_sec ?? 0
  const [{ day, slot }] = useState(() => vnSlot(new Date()))
  const open = policy.body.schedule[day]?.[slot] === "1"
  const left = today.limit_today_sec != null ? Math.max(0, today.limit_today_sec - used) : null
  const fun = policy.body.quota.groups.entertainment
  const funLeft = fun != null ? Math.max(0, fun - Math.floor((today.groups_today.entertainment ?? 0) / 60)) : null
  const d = policy.body.domains
  return (
    <section className="g-hero g-hide-under-drawer" aria-labelledby="g-h1">
      <span className="g-chip g-glass g-sheen">
        Người Bạn Đồng Hành · Minh bạch &amp; Đồng thuận
      </span>
      <h1 id="g-h1" className="g-h1">
        <span className="ln">
          <span>
            {child.nickname} {left == null ? "không giới hạn giờ" : left === 0 ? "đã hết giờ" : left < 3600 ? `còn ${Math.max(1, Math.floor(left / 60))} phút` : `còn ${shortDuration(left)}`}
          </span>
        </span>
        <span className="ln sm">
          <span>{open ? "Đang trong giờ dùng máy" : "Đang ngoài giờ dùng máy"}</span>
        </span>
      </h1>
      <p className="g-blurb">
        Bé {child.nickname} đã dùng {shortDuration(used)}
        {today.limit_today_sec != null ? ` / ${shortDuration(today.limit_today_sec)}` : ""} hôm nay
        {funLeft != null ? ` (còn ${shortDuration(funLeft * 60)} giải trí)` : ""}. {d.safesearch ? "Lọc web DNS & SafeSearch đang bật" : "Lọc web DNS đang bật"} — không chụp màn hình, không lưu lịch sử URL. Dữ liệu tự động xóa sau 90 ngày.
      </p>
    </section>
  )
}

type CmdType = "take_break" | "lift_limit" | "lock_now" | "unlock"

export function Rail({ base, child, policy, today, devices, pending, reload }: { base: string; child: Child; policy: Policy; today: Report; devices: Device[]; pending: KidRequest[]; reload: () => void }) {
  const [done, setDone] = useState<Record<number, string>>({})
  const [busy, setBusy] = useState(false)
  const q = policy.body.quota
  const used = today.days.at(-1)?.used_sec ?? 0
  const preset = PRESETS.find((p) => p.key === matchPreset(policy.body))
  const age = new Date().getFullYear() - child.birth_year
  const fun = q.groups.entertainment
  const metric =
    fun != null
      ? { value: Math.max(0, fun - Math.floor((today.groups_today.entertainment ?? 0) / 60)), sub: `Giải trí còn lại / ${shortDuration(fun * 60)}` }
      : today.limit_today_sec != null
        ? { value: Math.floor(used / 60), sub: `Đã dùng hôm nay / ${shortDuration(today.limit_today_sec)}` }
        : null
  const study = today.by_group.find((g) => g.group === "education")?.pct ?? 0
  const dnsSafe = policy.body.domains.safesearch && policy.body.domains.block_doh
  const req = pending[0]
  const device = [...devices].filter((d) => !d.revoked).sort((a, b) => (b.last_seen ?? "").localeCompare(a.last_seen ?? ""))[0]
  const states = groupStates(q.groups, q.windows, today.groups_today, new Date())

  async function resolve(r: KidRequest, status: "approved" | "denied") {
    setBusy(true)
    try {
      await send(`/api/requests/${r.id}`, "PATCH", { status })
      setDone({ ...done, [r.id]: status === "approved" ? "Đã duyệt" : "Đã từ chối" })
      toast.success(status === "approved" ? `Đã duyệt. Máy của bé ${child.nickname} sẽ nhận ngay` : "Đã từ chối yêu cầu")
      reload()
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }

  async function command(type: CmdType) {
    if (!device) return
    try {
      const body = type === "take_break" ? { type, minutes: 15 } : { type }
      const r = await send<{ delivered: boolean }>(`/api/devices/${device.id}/commands`, "POST", body)
      const what = { take_break: "Nghỉ 15 phút", lift_limit: "Bỏ giới hạn hôm nay", lock_now: "Khóa máy (bé được nhắc lưu bài trước)", unlock: "Mở khóa" }[type]
      toast.success(r.delivered ? `${what}: đã gửi, máy bé ${child.nickname} hiện thông báo công khai` : `${what}: ${offlineNote(type)}`)
      reload()
    } catch (e) {
      toast.error(errText(e))
    }
  }

  return (
    <aside className="g-rail" aria-label="Tóm tắt hôm nay">
      <section className="g-card big g-sheen" aria-labelledby="g-a">
        <p id="g-a" className="g-k">
          <span>
            Bé {child.nickname} · {preset ? `${preset.label} (${preset.tone})` : `${age} tuổi (tùy chỉnh)`}
          </span>
          <ShieldCheck aria-hidden />
        </p>
        {metric ? (
          <>
            <p className="g-big">
              {metric.value >= 60 && (
                <>
                  {Math.floor(metric.value / 60)}
                  <small>g </small>
                </>
              )}
              {metric.value % 60 || metric.value < 60 ? (
                <>
                  {metric.value % 60}
                  <small>p</small>
                </>
              ) : null}
            </p>
            <p className="g-sub">{metric.sub}</p>
          </>
        ) : (
          <>
            <p className="g-big" style={{ fontSize: "calc(46 * var(--u))", letterSpacing: 0 }}>
              Không giới hạn
            </p>
            <p className="g-sub">Hôm nay bạn đã bỏ giới hạn thời gian</p>
          </>
        )}
        <div className="g-minis">
          <div>
            <b>
              <BookOpen aria-hidden /> {study}%
            </b>
            Học tập
          </div>
          <div title="Mỗi phiên bản luật được ký Ed25519; máy của bé từ chối luật bị sửa">
            <b>
              <Signature aria-hidden /> Đã ký
            </b>
            Luật v{policy.version}
          </div>
          <div>
            <b>
              <ShieldCheck aria-hidden /> {dnsSafe ? "An toàn" : "Một phần"}
            </b>
            DNS
          </div>
        </div>
      </section>

      <section className="g-card g-sheen" aria-labelledby="g-b">
        <p id="g-b" className="g-k">
          <span className={req ? "g-tag" : ""}>{req ? "Yêu cầu đang chờ" : "Yêu cầu từ con"}</span>
          {pending.length > 1 && <Link href={`${base}/requests`} className="underline underline-offset-4">+{pending.length - 1} yêu cầu khác</Link>}
        </p>
        {req ? (
          <>
            <p className="g-row-title">{req.type === "more_time" ? `Xin thêm +${req.minutes} phút` : `Mở lại trang ${req.subject}`}</p>
            {req.type === "more_time" && req.subject !== "screen_time" && <p className="g-sub">&ldquo;{req.subject}&rdquo;</p>}
            {done[req.id] ? (
              <p className="g-sub mt-3 flex items-center gap-1.5 font-semibold text-[var(--ink)]">
                <Check className="size-4" aria-hidden /> {done[req.id]}
              </p>
            ) : (
              <div className="g-btns">
                <button type="button" className="g-btn fill" disabled={busy} onClick={() => resolve(req, "approved")}>
                  <Check aria-hidden /> Duyệt
                </button>
                <button type="button" className="g-btn" disabled={busy} onClick={() => resolve(req, "denied")}>
                  <X aria-hidden /> Từ chối
                </button>
              </div>
            )}
          </>
        ) : (
          <p className="g-sub">Chưa có yêu cầu nào. Khi bé xin thêm giờ hoặc báo trang chặn nhầm, yêu cầu hiện ở đây.</p>
        )}
      </section>

      <section className="g-card g-sheen" aria-labelledby="g-c">
        <p id="g-c" className="g-k">
          <span>Khung giờ hôm nay</span>
          <Link href={`${base}/apps`} aria-label="Mở Ứng dụng & Khung giờ">
            <SquareArrowOutUpRight aria-hidden />
          </Link>
        </p>
        {states.length ? (
          <div className="g-pills">
            {states.map((s) => (
              <div key={s.group} className="g-pill" title={s.rule}>
                <i className={s.tone} aria-hidden /> {s.label}
                <span className="s">{s.text}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="g-sub">Chưa đặt ngân sách hay khung giờ cho nhóm nào.</p>
        )}
      </section>

      <section className="g-card g-sheen" aria-labelledby="g-d">
        <p id="g-d" className="g-k">
          <span title={device?.name}>Lệnh công khai tới máy bé</span>
        </p>
        {device ? (
          <div className="g-btns two">
            <button type="button" className="g-btn" onClick={() => command("take_break")}>
              <Coffee aria-hidden /> Nghỉ 15p
            </button>
            <button type="button" className="g-btn" title="Không giới hạn số phút hôm nay; khung giờ vẫn giữ" onClick={() => command("lift_limit")}>
              <NoLimit aria-hidden /> Bỏ giới hạn
            </button>
            <button type="button" className="g-btn" onClick={() => command("lock_now")}>
              <Lock aria-hidden /> Khóa máy
            </button>
            <button type="button" className="g-btn" onClick={() => command("unlock")}>
              <LockOpen aria-hidden /> Mở khóa
            </button>
          </div>
        ) : (
          <p className="g-sub">
            Chưa có máy nào được ghép đôi. <Link href={`${base}/remote`} className="underline underline-offset-4">Ghép đôi máy</Link>
          </p>
        )}
      </section>
    </aside>
  )
}
