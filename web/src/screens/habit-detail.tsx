import { useState } from "react"
import { ArrowLeft, Bell, Pencil, ChevronLeft, ChevronRight, Flame, Snowflake, Trophy } from "lucide-react"
import { motion } from "motion/react"
import { HabitIcon } from "@/components/habit-row"
import { HabitForm } from "@/components/habit-form"
import { Button } from "@/components/ui/button"
import { useHabitStats, useLogWriter, useReminders, useSession, useStatuses, useYear } from "@/lib/data"
import { goBack, navigate, switchTab } from "@/lib/router"
import { addDays, colorOf, iso, percent, MONTHS, scheduleLabel, streakLabel, shiftMonth, weekday, WEEKDAYS, periodUnitLabel, type Habit, type Status } from "@/lib/rules"
import { cn } from "@/lib/utils"

const CELL: Record<Status, string> = {
  done: "",
  failed: "text-rose-300 ring-1 ring-rose-500/40",
  skipped: "bg-white/10 text-muted-foreground line-through",
  pending: "ring-1 ring-primary/60",
  slipped: "text-amber-300 ring-1 ring-amber-400/40",
  frozen: "text-sky-300 ring-1 ring-sky-400/40",
  not_due: "text-muted-foreground/60",
}

function monthDays(month: string): (string | null)[] {
  const [year, number] = month.split("-").map(Number)
  const first = iso(new Date(Date.UTC(year, number - 1, 1)))
  const length = new Date(Date.UTC(year, number, 0)).getUTCDate()
  return [...Array(weekday(first)).fill(null), ...Array.from({ length }, (_, i) => addDays(first, i))]
}

export function HabitDetail({ habit, editing }: { habit: Habit; editing: boolean }) {
  const { today } = useSession()
  const statusOf = useStatuses()
  const writer = useLogWriter()
  const [month, setMonth] = useState(today.slice(0, 7))
  const [year, monthNumber] = month.split("-").map(Number)
  const overall = useHabitStats(habit.id).data
  const monthView = useYear(year).data?.habits.find((h) => h.habit_id === habit.id)
  const monthly = monthView?.months.find((m) => m.month === month)
  const reminders = (useReminders(habit.id).data ?? []).filter((r) => r.enabled).map((r) => r.time_local.slice(0, 5))
  const color = colorOf(habit)

  const tracked = (day: string) => day >= habit.start_date && day <= today
  const canGoBack = month > habit.start_date.slice(0, 7)
  const canGoForward = month < today.slice(0, 7)

  async function cycle(day: string) {
    if (!tracked(day)) return
    const log = await writer.read(habit.id, day)
    const target = habit.schedule.times_per_day
    if (log.skipped) await writer.write(habit.id, day, { ...log, done_count: 0, skipped: false, missed: false })
    else if (log.done_count >= target) await writer.write(habit.id, day, { ...log, done_count: 0, skipped: true, missed: false })
    else await writer.write(habit.id, day, { ...log, done_count: target, skipped: false, missed: false })
  }

  const yearStart = addDays(today, -7 * 26 - weekday(today))
  const heatmap = Array.from({ length: 27 }, (_, w) => Array.from({ length: 7 }, (_, d) => addDays(yearStart, w * 7 + d)))

  return (
    <motion.div initial={{ x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} className="space-y-5">
      <header className="flex items-center gap-3 pt-2">
        <Button variant="ghost" size="icon" className="rounded-full" onClick={() => goBack("/habits")} aria-label="Volver">
          <ArrowLeft />
        </Button>
        <HabitIcon habit={habit} />
        <div className="min-w-0">
          <h1 className="truncate text-xl font-semibold">{habit.name}</h1>
          <p className="flex items-center gap-1 text-xs text-muted-foreground">
            {scheduleLabel(habit)}
            {reminders.length > 0 && (
              <>
                · <Bell className="size-3" /> {reminders.join(", ")}
              </>
            )}
          </p>
        </div>
        <Button variant="ghost" size="icon" className="ml-auto rounded-full" onClick={() => navigate(`/habits/${habit.id}/edit`)} aria-label="Editar hábito">
          <Pencil />
        </Button>
      </header>
      {editing && <HabitForm habit={habit} onClose={() => goBack(`/habits/${habit.id}`)} onArchived={() => switchTab("/habits")} />}

      <div className="grid grid-cols-2 gap-2">
        <StatCard icon={<Flame className="size-4 text-orange-400" />} label="Racha actual" value={overall ? streakLabel(habit.schedule, overall.current_streak) : "–"} />
        <StatCard icon={<Trophy className="size-4 text-amber-300" />} label="Mejor racha" value={overall ? streakLabel(habit.schedule, overall.best_streak) : "–"} />
        <StatCard label="Cumplimiento" value={overall?.percentage == null ? "Sin datos" : `${percent(overall.percentage)}%`} accent={color} percentage={overall?.percentage ?? 0} />
        <StatCard label={habit.kind === "limit" ? "Cumplidos · fallados" : "Hechos · fallados"} value={overall ? `${overall.done} · ${overall.failed}` : "–"} />
        {overall && overall.freeze_max > 0 && (
          <div className="col-span-2">
            <StatCard
              icon={<Snowflake className="size-4 text-sky-300" />}
              label={`Comodines · próximo en ${habit.schedule.freeze_every - overall.freeze_progress} ${periodUnitLabel(habit.schedule)}`}
              value={`${overall.freezes} de ${overall.freeze_max}`}
            />
          </div>
        )}
      </div>

      <section className="rounded-3xl border border-white/10 bg-card p-4">
        <div className="mb-3 flex items-center justify-between">
          <Button variant="ghost" size="icon-sm" disabled={!canGoBack} onClick={() => setMonth(shiftMonth(month, -1))} aria-label="Mes anterior">
            <ChevronLeft />
          </Button>
          <div className="text-center">
            <p className="font-medium capitalize">
              {MONTHS[monthNumber - 1]} {year}
            </p>
            <p className="text-xs text-muted-foreground">{percent(monthly?.percentage)}% este mes</p>
          </div>
          <Button variant="ghost" size="icon-sm" disabled={!canGoForward} onClick={() => setMonth(shiftMonth(month, 1))} aria-label="Mes siguiente">
            <ChevronRight />
          </Button>
        </div>
        <div className="grid grid-cols-7 gap-1 text-center">
          {WEEKDAYS.map((w) => (
            <span key={w} className="pb-1 text-[11px] text-muted-foreground capitalize">
              {w.slice(0, 2)}
            </span>
          ))}
          {monthDays(month).map((day, i) => {
            if (!day) return <span key={`blank-${i}`} />
            const st: Status = tracked(day) ? (monthView?.days[day] ?? "not_due") : "not_due"
            return (
              <motion.button
                key={day}
                whileTap={{ scale: 0.85 }}
                disabled={!tracked(day)}
                onClick={() => cycle(day)}
                className={cn("grid aspect-square place-items-center rounded-xl text-sm tabular-nums disabled:opacity-30", CELL[st], day === today && "font-bold")}
                style={st === "done" ? { background: color, color: "white" } : undefined}
              >
                {+day.slice(8)}
              </motion.button>
            )
          })}
        </div>
        <p className="mt-3 text-center text-[11px] text-muted-foreground">Toca un día pasado: {habit.kind === "limit" ? "lo hice" : "hecho"} → saltado → vacío</p>
      </section>

      <section className="rounded-3xl border border-white/10 bg-card p-4">
        <p className="mb-3 text-sm font-medium">Últimos 6 meses</p>
        <div className="flex justify-between gap-[3px]">
          {heatmap.map((week, w) => (
            <div key={w} className="flex flex-1 flex-col gap-[3px]">
              {week.map((day) => {
                const st = statusOf(habit.id, day)
                return (
                  <span
                    key={day}
                    className={cn("aspect-square rounded-[3px]", st === "failed" ? "bg-white/30" : st === "done" ? "" : "bg-white/10")}
                    style={st === "done" ? { background: color } : undefined}
                  />
                )
              })}
            </div>
          ))}
        </div>
      </section>
    </motion.div>
  )
}

function StatCard({ icon, label, value, accent, percentage }: { icon?: React.ReactNode; label: string; value: React.ReactNode; accent?: string; percentage?: number }) {
  return (
    <div className="rounded-3xl border border-white/10 bg-card p-4">
      <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
        {icon}
        {label}
      </p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {accent && (
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/15">
          <div className="h-full rounded-full" style={{ width: `${percentage}%`, background: accent }} />
        </div>
      )}
    </div>
  )
}
