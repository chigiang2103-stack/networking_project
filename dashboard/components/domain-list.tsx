"use client"

import { useState } from "react"
import { Plus, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { normalizeDomain } from "@/lib/domain"

export function DomainList({
  id,
  label,
  hint,
  items,
  onChange,
}: {
  id: string
  label: string
  hint: string
  items: string[]
  onChange: (v: string[]) => void
}) {
  const [text, setText] = useState("")
  const [err, setErr] = useState<string | null>(null)

  function add(e: React.FormEvent) {
    e.preventDefault()
    const r = normalizeDomain(text)
    if (!r.ok) return setErr(r.error)
    if (items.includes(r.value))
      return setErr("Tên miền này đã có trong danh sách")
    onChange([...items, r.value])
    setText("")
    setErr(null)
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <h3 className="font-medium">{label}</h3>
        <p className="text-sm text-muted-foreground">{hint}</p>
      </div>
      <div className="flex items-end gap-2">
        <div className="flex min-w-0 flex-1 flex-col gap-1.5">
          <Label htmlFor={id}>Thêm tên miền</Label>
          <Input
            id={id}
            value={text}
            placeholder="ten-trang.vn"
            autoCapitalize="none"
            autoCorrect="off"
            aria-invalid={err ? true : undefined}
            aria-describedby={err ? `${id}-err` : undefined}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && add(e)}
          />
        </div>
        <Button
          type="button"
          variant="outline"
          onClick={add}
          aria-label={`Thêm vào ${label}`}
        >
          <Plus aria-hidden /> Thêm
        </Button>
      </div>
      {err && (
        <p
          id={`${id}-err`}
          role="alert"
          className="text-sm font-medium text-destructive"
        >
          {err}
        </p>
      )}
      {items.length === 0 ? (
        <p className="text-sm text-muted-foreground">Chưa có tên miền nào.</p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {items.map((d) => (
            <li
              key={d}
              className="flex items-center gap-1 rounded-lg bg-muted py-1 pr-1 pl-3 text-sm"
            >
              <span className="break-all">{d}</span>
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={`Xóa ${d}`}
                onClick={() => onChange(items.filter((x) => x !== d))}
              >
                <X aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
