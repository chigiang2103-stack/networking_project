"use client"

import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { formatDay } from "@/lib/time"
import type { Report } from "@/lib/types"

const config = { minutes: { label: "Số phút", color: "var(--chart-2)" } } satisfies ChartConfig

export function UsageChart({ days, large }: { days: Report["days"]; large?: boolean }) {
  const data = days.map((d) => ({ day: formatDay(d.day), minutes: Math.round(d.used_sec / 60) }))
  return (
    <div>
      <ChartContainer config={config} className={large ? "h-64 w-full" : "h-56 w-full"}>
        <BarChart data={data} accessibilityLayer>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fontSize: large ? 14 : 12 }} />
          <YAxis width={36} tickLine={false} axisLine={false} allowDecimals={false} />
          <ChartTooltip content={<ChartTooltipContent />} />
          <Bar dataKey="minutes" fill="var(--color-minutes)" radius={4} />
        </BarChart>
      </ChartContainer>
      <table className="sr-only">
        <caption>Thời gian dùng máy theo ngày</caption>
        <tbody>
          {data.map((d) => (
            <tr key={d.day}>
              <th scope="row">{d.day}</th>
              <td>{d.minutes} phút</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
