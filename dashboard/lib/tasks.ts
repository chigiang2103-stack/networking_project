import type { PresetKey } from "./presets"
import { formatVnDate } from "./time"
import type { Task } from "./types"

export const KIND: Record<Task["kind"], string> = {
  chore: "Việc nhà",
  study: "Bài tập",
  other: "Việc khác",
}

/** Ideas by age, light and safe things only. The parent can still change one before giving it. */
export const SUGGESTIONS: Record<
  PresetKey,
  [title: string, minutes: number, kind: Task["kind"]][]
> = {
  "6-8": [
    ["Xếp đồ chơi và sách vở vào chỗ", 10, "chore"],
    ["Tự gấp quần áo của mình", 15, "chore"],
    ["Lau bàn ăn sau bữa cơm", 10, "chore"],
    ["Tưới cây", 10, "chore"],
    ["Đọc to 2 trang sách cho bố mẹ nghe", 15, "study"],
    ["Làm 10 phép tính cộng trừ", 10, "study"],
    ["Tập viết một trang vở", 15, "study"],
    ["Chơi ngoài trời 20 phút", 15, "other"],
  ],
  "9-11": [
    ["Quét phòng của mình", 15, "chore"],
    ["Rửa bát sau bữa tối", 20, "chore"],
    ["Nhặt rau cùng bố mẹ", 15, "chore"],
    ["Gấp quần áo cho cả nhà", 20, "chore"],
    ["Làm xong bài tập về nhà hôm nay", 20, "study"],
    ["Đọc 10 trang sách rồi kể lại", 20, "study"],
    ["Học 10 từ tiếng Anh mới", 15, "study"],
    ["Đi bộ hoặc đạp xe 30 phút", 20, "other"],
  ],
  "12-14": [
    ["Nấu cơm bằng nồi cơm điện", 20, "chore"],
    ["Lau nhà", 20, "chore"],
    ["Phơi và gấp quần áo", 20, "chore"],
    ["Làm xong bài tập về nhà hôm nay", 25, "study"],
    ["Đọc một chương sách rồi viết 5 câu tóm tắt", 25, "study"],
    ["Viết một đoạn văn tiếng Anh 80 từ", 25, "study"],
    ["Làm một đề ôn Toán", 30, "study"],
    ["Tập thể dục 30 phút", 20, "other"],
  ],
}

/** What the child's screen shows: everything unfinished, and what was rewarded today (Vietnam day). */
export function kidTasks(list: Task[], now: Date): Task[] {
  const today = formatVnDate(now.toISOString()) // no year needed: tasks are deleted after 90 days
  return list.filter(
    (t) =>
      t.status !== "approved" ||
      (t.resolved_at && formatVnDate(t.resolved_at) === today)
  )
}
