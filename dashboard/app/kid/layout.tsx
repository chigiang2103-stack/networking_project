import { Suspense } from "react"
import { KidStage } from "@/components/shell/kid-stage"
import { kidFont } from "@/lib/kid-font"

export default function KidLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={kidFont.variable}>
      <Suspense fallback={null}>
        <KidStage>{children}</KidStage>
      </Suspense>
    </div>
  )
}
