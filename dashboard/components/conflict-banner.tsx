import { Button } from "@/components/ui/button"

export function ConflictBanner({ onReload }: { onReload: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded-xl bg-sun-soft p-4"
    >
      <p className="flex-1 text-sm font-medium">
        Luật vừa được sửa ở nơi khác. Tải lại để xem bản mới
      </p>
      <Button onClick={onReload}>Tải lại</Button>
    </div>
  )
}
