"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { Download } from "lucide-react"
import { AppBars, GroupBars, SiteBars } from "@/components/bar-list"
import { DayStrip, StripKey } from "@/components/day-strip"
import { Segmented } from "@/components/segmented"
import { Gate } from "@/components/states"
import { buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { WeekBars } from "@/components/week-bars"
import { useLoad } from "@/hooks/use-load"
import { useNow } from "@/hooks/use-now"
import { api } from "@/lib/api"
import { vnMinute, vnSlot } from "@/lib/schedule"
import { formatSeconds } from "@/lib/time"
import type { Policy, Report } from "@/lib/types"
import { cn } from "@/lib/utils"

const RANGES = [
  ["day", "Hôm nay"],
  ["week", "7 ngày"],
] as const

export default function ReportsPage() {
  const { id } = useParams<{ id: string }>()
  const now = useNow()
  const [range, setRange] = useState<"day" | "week">("day")
  const policy = useLoad(() => api<Policy>(`/api/children/${id}/policy`), [id])
  const rep = useLoad(
    () => api<Report>(`/api/children/${id}/reports?range=${range}`),
    [id, range]
  )

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented
          label="Khoảng thời gian"
          options={RANGES}
          value={range}
          onChange={setRange}
        />
        <a
          href={`/api/children/${id}/reports?range=${range}&format=csv`}
          download
          className={cn(buttonVariants({ variant: "outline" }))}
        >
          <Download aria-hidden /> Tải CSV
        </a>
      </div>
      <Gate state={rep}>
        {(r) => (
          <>
            <Card>
              <CardHeader>
                <CardTitle>
                  {r.range === "day"
                    ? "Thời gian dùng máy hôm nay"
                    : "Thời gian dùng máy 7 ngày qua"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="mb-6 text-2xl font-semibold tabular-nums">
                  {formatSeconds(r.days.reduce((s, d) => s + d.used_sec, 0))}
                </p>
                {r.range === "week" ? (
                  <WeekBars days={r.days} />
                ) : (
                  <div className="flex flex-col gap-4">
                    <DayStrip
                      row={policy.data?.body.schedule[vnSlot(now).day] ?? ""}
                      use={r.use_by_slot}
                      minute={vnMinute(now)}
                    />
                    <StripKey who="bé" />
                  </div>
                )}
              </CardContent>
            </Card>
            <div className="grid items-start gap-6 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Ứng dụng dùng nhiều nhất</CardTitle>
                </CardHeader>
                <CardContent>
                  <AppBars
                    rows={r.top_apps}
                    empty="Chưa có dữ liệu ứng dụng."
                  />
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Trang web vào nhiều nhất</CardTitle>
                </CardHeader>
                <CardContent>
                  <SiteBars
                    rows={r.top_domains}
                    empty="Chưa có dữ liệu trang web."
                  />
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Phân bổ theo nhóm</CardTitle>
                </CardHeader>
                <CardContent>
                  <GroupBars
                    rows={r.by_group}
                    empty="Chưa có dữ liệu theo nhóm. Xếp ứng dụng vào nhóm ở mục Ứng dụng và khung giờ."
                  />
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Số lần bị chặn</CardTitle>
                </CardHeader>
                <CardContent>
                  <dl className="flex gap-8 text-sm">
                    <div>
                      <dt className="text-muted-foreground">Ứng dụng</dt>
                      <dd className="mt-1 text-xl font-medium tabular-nums">
                        {r.blocked.apps}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-muted-foreground">Trang web</dt>
                      <dd className="mt-1 text-xl font-medium tabular-nums">
                        {r.blocked.domains}
                      </dd>
                    </div>
                  </dl>
                </CardContent>
              </Card>
            </div>
            <p className="text-sm text-muted-foreground">
              Dữ liệu tự xóa sau 90 ngày.
            </p>
          </>
        )}
      </Gate>
    </div>
  )
}
