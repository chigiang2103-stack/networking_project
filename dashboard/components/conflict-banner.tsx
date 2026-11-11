import { Button } from "@/components/ui/button"

export function ConflictBanner({ onReload }: { onReload: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-amber-500/50 bg-amber-500/10 p-3">
      <p className="font-medium">Chính sách vừa được sửa ở nơi khác, hãy tải lại</p>
      <Button onClick={onReload} className="min-h-11">
        Tải lại
      </Button>
    </div>
  )
}
