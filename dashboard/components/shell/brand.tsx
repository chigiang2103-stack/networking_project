import { Eye } from "lucide-react"
import { cn } from "@/lib/utils"

/** The mark is the product's own picture: a day, the green part when the computer may be used, and "now". */
export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <svg viewBox="0 0 28 20" aria-hidden className="h-5 w-7">
        <rect
          y="5"
          width="28"
          height="12"
          rx="3"
          className="fill-foreground/15"
        />
        <rect x="8" y="5" width="14" height="12" className="fill-brand" />
        <rect
          x="16"
          y="1"
          width="2"
          height="18"
          rx="1"
          className="fill-foreground"
        />
      </svg>
      <span className="text-base font-semibold">OGK</span>
    </span>
  )
}

/** Said once per page: nothing here is done behind the child's back. */
export function SeenByChild({ className }: { className?: string }) {
  return (
    <p
      className={cn(
        "flex items-center gap-2 text-sm text-muted-foreground",
        className
      )}
    >
      <Eye className="size-4 shrink-0" strokeWidth={1.75} aria-hidden /> Bé cũng
      xem được mục này trên máy của mình
    </p>
  )
}
