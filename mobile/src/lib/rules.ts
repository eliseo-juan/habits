export type Status = "done" | "failed" | "skipped" | "pending" | "slipped" | "frozen" | "not_due"
export type Kind = "build" | "limit"

export type Schedule = {
  type: "daily" | "weekdays" | "times_per_period"
  times_per_day: number
  weekdays: number[] | null
  period_unit: "week" | "month" | null
  period_target: number | null
}

export type Priority = 0 | 1 | 2 | 3

export type Habit = {
  id: number
  name: string
  kind: Kind
  color: string | null
  icon: string | null
  priority: Priority
  start_date: string
  end_date: string | null
  stats_start_date: string | null
  // Streak freezes: one is earned every `freeze_every` days (or weeks or months) done in a row, up to `freeze_max`.
  // A setting of the habit that covers its whole history. 0 = off.
  freeze_every: number
  freeze_max: number
  schedule: Schedule
}
export type Look = Pick<Habit, "name" | "color" | "icon">

export type DayEntry = {
  habit_id: number
  status: Status
  done_count: number
  times_per_day: number
  period_done: number | null
  period_target: number | null
}

export type DayLog = { done_count: number; skipped: boolean; missed: boolean; note: string | null }
export const EMPTY_LOG: DayLog = { done_count: 0, skipped: false, missed: false, note: null }

export function periodUnitLabel(schedule: Schedule): string {
  if (schedule.type !== "times_per_period") return "días"
  return schedule.period_unit === "week" ? "semanas" : "meses"
}

export const WEEKDAYS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
export const WEEKDAYS_LONG = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
export const MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

export const parse = (day: string) => new Date(`${day}T00:00:00Z`)
export const iso = (d: Date) => d.toISOString().slice(0, 10)
export const addDays = (day: string, n: number) => {
  const d = parse(day)
  d.setUTCDate(d.getUTCDate() + n)
  return iso(d)
}
export const weekday = (day: string) => (parse(day).getUTCDay() + 6) % 7
export const dayOfMonth = (day: string) => parse(day).getUTCDate()

export function scheduleLabel({ schedule, kind }: Pick<Habit, "schedule" | "kind">): string {
  if (kind === "limit") return limitLabel(schedule)
  const times = schedule.times_per_day > 1 ? ` · ${schedule.times_per_day} veces` : ""
  if (schedule.type === "daily") return `Todos los días${times}`
  if (schedule.type === "weekdays") return (schedule.weekdays ?? []).map((i) => WEEKDAYS[i]).join(" ") + times
  return `${schedule.period_target} días ${schedule.period_unit === "week" ? "por semana" : "al mes"}`
}

function limitLabel(schedule: Schedule): string {
  if (schedule.type === "daily") return "Nunca"
  if (schedule.type === "weekdays") return `Nunca: ${(schedule.weekdays ?? []).map((i) => WEEKDAYS[i]).join(" ")}`
  return `Máx. ${schedule.period_target} ${schedule.period_target === 1 ? "día" : "días"} ${schedule.period_unit === "week" ? "por semana" : "al mes"}`
}

export const percent = (value: number | null | undefined) => (value === null || value === undefined ? "–" : String(Math.round(value)))

export function streakLabel(schedule: Schedule, streak: number): string {
  const unit = schedule.type !== "times_per_period" ? ["día", "días"] : schedule.period_unit === "week" ? ["semana", "semanas"] : ["mes", "meses"]
  return `${streak} ${streak === 1 ? unit[0] : unit[1]}`
}

// Colored flags: 0 is no flag.
export const PRIORITIES = [
  { id: 0, label: "Ninguna", color: null },
  { id: 1, label: "Baja", color: "#3b82f6" },
  { id: 2, label: "Media", color: "#eab308" },
  { id: 3, label: "Alta", color: "#ef4444" },
] as const

export const colorOf = (look: Look) => look.color ?? "#10b981"

// Hermes has no Intl.Segmenter, so a single emoji is recognised without splitting graphemes:
// short, no letters or digits. Anything else falls back to the name's initial.
export function emojiOf(look: Look): string {
  const icon = (look.icon ?? "").trim()
  const looksLikeEmoji = icon.length > 0 && icon.length <= 12 && !/[\p{L}\p{N}]/u.test(icon)
  return looksLikeEmoji ? icon : look.name.charAt(0).toUpperCase()
}

export function monthBounds(month: string): [string, string] {
  const [year, number] = month.split("-").map(Number)
  return [`${month}-01`, iso(new Date(Date.UTC(year, number, 0)))]
}

export function shiftMonth(month: string, delta: number): string {
  const [year, number] = month.split("-").map(Number)
  return iso(new Date(Date.UTC(year, number - 1 + delta, 1))).slice(0, 7)
}

export function dayTitle(day: string, today: string): string {
  if (day === today) return "Hoy"
  if (day === addDays(today, -1)) return "Ayer"
  if (day === addDays(today, 1)) return "Mañana"
  return WEEKDAYS_LONG[weekday(day)]
}
