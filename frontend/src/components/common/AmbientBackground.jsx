export default function AmbientBackground() {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
      <div className="ambient-grid" />
      <div className="ambient-glow left-[-12%] top-[-22%] h-[540px] w-[540px] bg-frost-500/[0.05]" />
      <div className="ambient-glow bottom-[-32%] right-[-16%] h-[640px] w-[640px] bg-thermal-500/[0.035]" />
    </div>
  )
}
