/** What happens to a command sent while the child's computer is off (server: services/commands.py). */
export function offlineNote(type: string): string {
  if (type === "take_break")
    return "máy đang tắt hoặc mất mạng, lệnh chỉ có tác dụng nếu máy kết nối lại trước khi hết giờ nghỉ"
  if (type === "add_minutes" || type === "lift_limit")
    return "máy đang tắt hoặc mất mạng, lệnh chỉ có tác dụng nếu máy kết nối lại trong hôm nay"
  return "máy đang tắt hoặc mất mạng, lệnh sẽ tới khi máy kết nối lại"
}
