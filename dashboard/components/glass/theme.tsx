"use client"

import { useEffect, useState } from "react"
import { RotateCcw, X } from "lucide-react"

type Preset = { name: string; accent: string; glass: string; light?: boolean; alpha?: number; scrim?: number }

/** Five looks; "Nắng Ấm" matches the sunlit family photo and is the default. */
export const GLASS_PRESETS: Preset[] = [
  { name: "Nắng Ấm", accent: "#f59e0b", glass: "28, 18, 12" },
  { name: "Xanh Bình Yên", accent: "#34d399", glass: "10, 30, 22" },
  { name: "Biển Sâu", accent: "#38bdf8", glass: "10, 22, 38" },
  { name: "Hoàng Hôn", accent: "#fb7185", glass: "38, 16, 24" },
  { name: "Kính Sáng", accent: "#d97706", glass: "255, 250, 245", light: true, alpha: 0.55, scrim: 0.18 },
]

export type GlassSettings = { preset: number; accent: string; blur: number; alpha: number; scrim: number }
export const GLASS_DEFAULT: GlassSettings = { preset: 0, accent: "#f59e0b", blur: 22, alpha: 0.42, scrim: 0.45 }
const KEY = "ogk-glass"

export function loadGlass(): GlassSettings {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? { ...GLASS_DEFAULT, ...JSON.parse(raw) } : GLASS_DEFAULT
  } catch {
    return GLASS_DEFAULT // private window / blocked storage: the default look still works
  }
}

function saveGlass(s: GlassSettings) {
  try {
    localStorage.setItem(KEY, JSON.stringify(s))
  } catch {}
}

export function applyGlass(s: GlassSettings) {
  const r = document.documentElement
  const p = GLASS_PRESETS[s.preset] ?? GLASS_PRESETS[0]
  const set = (k: string, v: string) => r.style.setProperty(k, v)
  set("--g-accent", s.accent)
  set("--glass-rgb", p.glass)
  set("--glass-blur", String(s.blur))
  set("--glass-alpha", String(s.alpha))
  set("--scrim-alpha", String(s.scrim))
  if (p.light) {
    r.dataset.glassLight = ""
    set("--ink", "#1f140d")
    set("--ink-rgb", "31, 20, 13")
    set("--ink-muted", "rgba(31, 20, 13, 0.75)")
    set("--glass-border", "rgba(31, 20, 13, 0.16)")
  } else {
    delete r.dataset.glassLight
    for (const k of ["--ink", "--ink-rgb", "--ink-muted", "--glass-border"]) r.style.removeProperty(k)
  }
}

export function ThemeCustomizer({ onClose }: { onClose: () => void }) {
  const [s, setS] = useState<GlassSettings>(loadGlass)
  useEffect(() => {
    applyGlass(s)
    saveGlass(s)
  }, [s])
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose()
    window.addEventListener("keydown", esc)
    return () => window.removeEventListener("keydown", esc)
  }, [onClose])

  const pick = (i: number) => {
    const p = GLASS_PRESETS[i]
    setS({ preset: i, accent: p.accent, blur: GLASS_DEFAULT.blur, alpha: p.alpha ?? GLASS_DEFAULT.alpha, scrim: p.scrim ?? GLASS_DEFAULT.scrim })
  }
  const slider = (label: string, key: "blur" | "alpha" | "scrim", min: number, max: number, step: number) => (
    <label>
      <span className="flex justify-between">
        {label} <b className="text-[var(--ink)] tabular-nums">{s[key]}</b>
      </span>
      <input type="range" min={min} max={max} step={step} value={s[key]} onChange={(e) => setS({ ...s, [key]: Number(e.target.value) })} />
    </label>
  )

  return (
    <div className="g-pop g-card" role="dialog" aria-label="Màu và kính">
      <div className="flex items-center justify-between">
        <h3>Màu &amp; kính</h3>
        <button type="button" onClick={onClose} aria-label="Đóng" className="grid size-9 place-items-center rounded-full hover:bg-[rgba(var(--ink-rgb),.12)]">
          <X className="size-4" />
        </button>
      </div>
      <div className="g-swatches" role="group" aria-label="Bộ màu">
        {GLASS_PRESETS.map((p, i) => (
          <button
            key={p.name}
            type="button"
            title={p.name}
            aria-label={p.name}
            aria-pressed={s.preset === i}
            onClick={() => pick(i)}
            className="g-swatch"
            style={{ background: `linear-gradient(135deg, ${p.accent} 0 50%, rgb(${p.glass}) 50% 100%)` }}
          />
        ))}
      </div>
      <p className="text-[13px] text-[var(--ink-muted)]">{GLASS_PRESETS[s.preset]?.name}</p>
      <label>
        Màu nhấn
        <input type="color" value={s.accent} onChange={(e) => setS({ ...s, accent: e.target.value })} className="h-10 w-full cursor-pointer rounded-lg bg-transparent" />
      </label>
      {slider("Độ mờ kính", "blur", 8, 34, 1)}
      {slider("Độ đậm thẻ kính", "alpha", 0.18, 0.72, 0.01)}
      {slider("Độ tối nền bảo vệ chữ", "scrim", 0.15, 0.75, 0.01)}
      <button type="button" onClick={() => pick(0)} className="g-btn mt-4 w-full justify-center">
        <RotateCcw /> Khôi phục mặc định
      </button>
    </div>
  )
}
