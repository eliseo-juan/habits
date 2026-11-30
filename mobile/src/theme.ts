// Dark palette of the PWA (web/src/index.css, `.dark`), converted from oklch to hex.
export const colors = {
  background: "#0b0d12",
  card: "#1b1e25",
  popover: "#22252d",
  foreground: "#fafafa",
  muted: "#33363e",
  mutedForeground: "#b6bac4",
  primary: "#4ddba5",
  primaryForeground: "#06261a",
  destructive: "#f87171",
  rose: "#fda4af",
  roseRing: "rgba(244,63,94,0.4)",
  sky: "#7dd3fc",
  skyRing: "rgba(56,189,248,0.4)",
  amber: "#fcd34d",
  amberRing: "rgba(251,191,36,0.4)",
  orange: "#fdba74",
  orangeBg: "rgba(249,115,22,0.1)",
  orangeRing: "rgba(249,115,22,0.2)",
  border: "rgba(255,255,255,0.1)",
  white05: "rgba(255,255,255,0.05)",
  white10: "rgba(255,255,255,0.1)",
  white15: "rgba(255,255,255,0.15)",
  white20: "rgba(255,255,255,0.2)",
  white30: "rgba(255,255,255,0.3)",
} as const

export const radius = { sm: 10, md: 16, lg: 24, xl: 32 } as const

export const HABIT_COLORS = ["#10b981", "#3b82f6", "#8b5cf6", "#ec4899", "#f43f5e", "#f97316", "#eab308", "#14b8a6"]

export const headerOptions = {
  headerStyle: { backgroundColor: colors.background },
  headerTintColor: colors.foreground,
  headerTitleStyle: { fontWeight: "600" as const },
  headerShadowVisible: false,
}

export const motion = { duration: 220 } as const
