import type { Device } from "./types"

const ONLINE_MS = 3 * 60_000 // three missed heartbeats

export const isOnline = (d: Device, now: number) =>
  !!d.last_seen && now - Date.parse(d.last_seen) < ONLINE_MS

/** Computers that are on, but where OGK stopped itself because its tray icon cannot be shown. */
export const pausedDevices = (list: Device[], now: number) =>
  list.filter((d) => !d.revoked && d.paused && isOnline(d, now))
