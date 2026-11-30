/** What happens to a command sent while the child's computer is off (server: services/commands.py). */
export function offlineNote(type: string): string {
  if (type === "take_break") return "máy đang offline, chỉ áp dụng nếu máy online trước khi hết giờ nghỉ"
  if (type === "add_minutes" || type === "lift_limit") return "máy đang offline, chỉ áp dụng nếu máy online trong hôm nay"
  return "máy đang offline, lệnh sẽ tới khi máy online"
}
