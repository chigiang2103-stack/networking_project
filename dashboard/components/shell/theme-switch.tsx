"use client"

import { useSyncExternalStore } from "react"
import { Monitor, Moon, Sun } from "lucide-react"
import { useTheme } from "next-themes"
import { cn } from "@/lib/utils"

const MODES = [
  ["light", "Sáng", Sun],
  ["dark", "Tối", Moon],
  ["system", "Theo hệ thống", Monitor],
] as const

const noop = () => () => {}

/** Sáng / Tối / Theo hệ thống; the "d" key in ThemeProvider still flips light and dark. */
export function ThemeSwitch({ className }: { className?: string }) {
  const { theme, setTheme } = useTheme()
  // the stored theme is only known in the browser: render nothing pressed on the server
  const mounted = useSyncExternalStore(
    noop,
    () => true,
    () => false
  )
  return (
    <div
      role="group"
      aria-label="Giao diện"
      className={cn("inline-flex shrink-0 rounded-lg bg-muted p-1", className)}
    >
      {MODES.map(([key, label, Icon]) => {
        const on = mounted && theme === key
        return (
          <button
            key={key}
            type="button"
            title={label}
            aria-label={label}
            aria-pressed={on}
            onClick={() => setTheme(key)}
            className={cn(
              "grid size-6 place-items-center rounded-[4px] transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
              on
                ? "bg-card text-foreground shadow-xs"
                : "text-muted-foreground hover:text-foreground"
            )}
          >
            <Icon className="size-4" strokeWidth={1.75} aria-hidden />
          </button>
        )
      })}
    </div>
  )
}
