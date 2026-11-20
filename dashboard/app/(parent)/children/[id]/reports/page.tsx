"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { Download } from "lucide-react"
import { Gate } from "@/components/states"
import { GroupBars } from "@/components/group-bars"
import { UsageChart } from "@/components/usage-chart"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { buttonVariants } from "@/components/ui/button"
import { Button } from "@/components/ui/button"
import { useLoad } from "@/hooks/use-load"
import { api } from "@/lib/api"
import { formatSeconds } from "@/lib/time"
import type { Report } from "@/lib/types"
import { cn } from "@/lib/utils"

function TopList({ title, rows, empty }: { title: string; rows: { name: string; value: string }[]; empty: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {rows.length === 0 ? (
          <p className="text-sm text-muted-foreground">{empty}</p>
        ) : (
          <ol className="flex flex-col divide-y">
            {rows.map((r, i) => (
              <li key={r.name} className="flex items-center justify-between gap-3 py-2">
                <span className="min-w-0 break-all">
                  {i + 1}. {r.name}
                </span>
                <span className="shrink-0 text-sm text-muted-foreground">{r.value}</span>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  )
}

export default function ReportsPage() {
  const { id } = useParams<{ id: string }>()
  const [range, setRange] = useState<"day" | "week">("day")
  const rep = useLoad(() => api<Report>(`/api/children/${id}/reports?range=${range}`), [id, range])

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Khoảng thời gian" className="flex gap-2">
          {(["day", "week"] as const).map((r) => (
            <Button key={r} variant={range === r ? "default" : "outline"} aria-pressed={range === r} onClick={() => setRange(r)} className="min-h-11 min-w-24">
              {r === "day" ? "Ngày" : "Tuần"}
            </Button>
          ))}
        </div>
        <a href={`/api/children/${id}/reports?range=${range}&format=csv`} download className={cn(buttonVariants({ variant: "outline" }), "min-h-11")}>
          <Download aria-hidden /> Tải CSV
        </a>
      </div>
      <Gate state={rep}>
        {(r) => (
          <>
            <Card>
              <CardHeader>
                <CardTitle>{r.range === "day" ? "Thời gian dùng máy hôm nay" : "Thời gian dùng máy 7 ngày qua"}</CardTitle>
              </CardHeader>
              <CardContent>
                {r.range === "day" ? (
                  <p className="text-3xl font-semibold">{formatSeconds(r.days[0]?.used_sec ?? 0)}</p>
                ) : (
                  <UsageChart days={r.days} />
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Phân bổ theo nhóm</CardTitle>
              </CardHeader>
              <CardContent>
                <GroupBars rows={r.by_group} />
              </CardContent>
            </Card>
            <div className="grid gap-4 md:grid-cols-2">
              <TopList title="Ứng dụng dùng nhiều nhất" empty="Chưa có dữ liệu ứng dụng." rows={r.top_apps.slice(0, 10).map((a) => ({ name: a.subject, value: formatSeconds(a.duration_sec) }))} />
              <TopList title="Trang web truy cập nhiều nhất" empty="Chưa có dữ liệu trang web." rows={r.top_domains.slice(0, 10).map((d) => ({ name: d.subject, value: `${d.count} lần` }))} />
            </div>
            <Card>
              <CardHeader>
                <CardTitle>Số lần bị chặn</CardTitle>
              </CardHeader>
              <CardContent className="flex gap-8">
                <p>
                  <span className="text-2xl font-semibold">{r.blocked.apps}</span> ứng dụng
                </p>
                <p>
                  <span className="text-2xl font-semibold">{r.blocked.domains}</span> trang web
                </p>
              </CardContent>
            </Card>
            <p className="text-sm text-muted-foreground">Báo cáo không chứa ảnh hay nội dung, chỉ là tên ứng dụng, tên miền và con số thời lượng. Bé xem được đúng báo cáo này. Dữ liệu tự xóa sau 90 ngày.</p>
          </>
        )}
      </Gate>
    </div>
  )
}
