import { Suspense } from "react"
import { GlassStage } from "@/components/glass/stage"
import { KidStage } from "@/components/glass/kid-stage"
import { kidFont } from "@/lib/kid-font"
import { cn } from "@/lib/utils"

export default function KidLayout({ children }: { children: React.ReactNode }) {
  return (
    <GlassStage className={cn(kidFont.variable)}>
      <Suspense fallback={null}>
        <KidStage>{children}</KidStage>
      </Suspense>
    </GlassStage>
  )
}
