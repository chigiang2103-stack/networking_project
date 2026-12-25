/** Names a child and a parent know, for the exe names the computer reports. */
const NAMES: Record<string, string> = {
  "applicationframehost.exe": "Ứng dụng từ Microsoft Store",
  "calculatorapp.exe": "Máy tính bỏ túi",
  "chrome.exe": "Google Chrome",
  "code.exe": "Visual Studio Code",
  "discord.exe": "Discord",
  "excel.exe": "Bảng tính (Excel)",
  "firefox.exe": "Firefox",
  "javaw.exe": "Minecraft hoặc ứng dụng Java",
  "minecraft.exe": "Minecraft",
  "minecraft.windows.exe": "Minecraft",
  "ms-teams.exe": "Microsoft Teams",
  "msedge.exe": "Microsoft Edge",
  "mspaint.exe": "Vẽ (Paint)",
  "notepad.exe": "Ghi chú (Notepad)",
  "photos.exe": "Ảnh",
  "powerpnt.exe": "Trình chiếu (PowerPoint)",
  "robloxplayerbeta.exe": "Roblox",
  "scratch.exe": "Scratch",
  "spotify.exe": "Spotify",
  "vlc.exe": "Xem phim (VLC)",
  "winword.exe": "Viết văn bản (Word)",
  "zalo.exe": "Zalo",
  "zoom.exe": "Zoom",
}

export const appName = (exe: string) =>
  NAMES[exe.toLowerCase()] ?? exe.replace(/\.exe$/i, "")
