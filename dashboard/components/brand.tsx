import { ShieldCheck } from "lucide-react"

export function Brand() {
  return (
    <span className="flex items-center gap-2.5 text-lg font-bold tracking-tight">
      <span className="flex size-8 items-center justify-center rounded-[10px] bg-brand text-brand-foreground">
        <ShieldCheck className="size-[18px]" aria-hidden />
      </span>
      OGK
    </span>
  )
}
