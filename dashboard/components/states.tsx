import { Loader2, TriangleAlert } from "lucide-react"
import { Button } from "@/components/ui/button"

export function Loading({ text = "Đang tải…" }: { text?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 py-8 text-muted-foreground">
      <Loader2 className="size-5 animate-spin" aria-hidden /> {text}
    </div>
  )
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-lg border border-destructive/40 bg-destructive/5 p-4">
      <p className="flex items-center gap-2 font-medium text-destructive">
        <TriangleAlert className="size-5" aria-hidden /> {message}
      </p>
      {onRetry && (
        <Button variant="outline" onClick={onRetry} className="min-h-11">
          Thử lại
        </Button>
      )}
    </div>
  )
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="rounded-2xl border border-dashed bg-card/60 px-6 py-10 text-center">
      <p className="font-medium">{title}</p>
      {hint && <p className="mt-1 text-sm text-muted-foreground">{hint}</p>}
    </div>
  )
}

export function Gate<T>({
  state,
  children,
}: {
  state: { data: T | null; error: string | null; loading: boolean; reload: () => void }
  children: (data: T) => React.ReactNode
}) {
  if (state.loading && !state.data) return <Loading />
  if (state.error && !state.data) return <ErrorBox message={state.error} onRetry={state.reload} />
  if (!state.data) return null
  return <>{children(state.data)}</>
}
