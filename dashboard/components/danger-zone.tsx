"use client"

import { useState } from "react"
import { Trash2 } from "lucide-react"
import { toast } from "sonner"
import { useChild } from "@/components/child-context"
import { ConfirmDialog } from "@/components/confirm-dialog"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { errText, send } from "@/lib/api"

export function Danger({
  childId,
  onWiped,
}: {
  childId: string
  onWiped: () => void
}) {
  const child = useChild()
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState("")
  const [busy, setBusy] = useState(false)

  async function wipe() {
    setBusy(true)
    try {
      await send(`/api/children/${childId}/data`, "DELETE")
      toast.success("Đã xóa toàn bộ dữ liệu của bé")
      setOpen(false)
      setTyped("")
      onWiped()
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Dữ liệu của bé</CardTitle>
        <CardDescription>
          Dữ liệu tự xóa sau 90 ngày. Bạn cũng có thể xóa ngay, kể cả dữ liệu
          lưu trên máy của bé.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Button variant="destructive" onClick={() => setOpen(true)}>
          <Trash2 aria-hidden /> Xóa toàn bộ dữ liệu của bé
        </Button>
        <ConfirmDialog
          open={open}
          onOpenChange={setOpen}
          title="Xóa toàn bộ dữ liệu?"
          description={`Việc này không thể hoàn tác. Gõ lại biệt danh "${child.nickname}" để xác nhận.`}
          confirmLabel="Xóa vĩnh viễn"
          destructive
          disabled={typed.trim() !== child.nickname}
          busy={busy}
          onConfirm={wipe}
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="wipe-confirm">Biệt danh</Label>
            <Input
              id="wipe-confirm"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              autoComplete="off"
            />
          </div>
        </ConfirmDialog>
      </CardContent>
    </Card>
  )
}
