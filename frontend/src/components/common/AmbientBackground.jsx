export default function AmbientBackground() {
  return (
    <div aria-hidden="true">
      <div className="ambient-grid" />
      <div
        className="ambient-glow -left-32 top-16 h-[420px] w-[420px] bg-frost-500/20"
        style={{ opacity: 0.18 }}
      />
      <div
        className="ambient-glow -right-40 top-[28rem] h-[520px] w-[520px] bg-thermal-500/25"
        style={{ opacity: 0.14 }}
      />
      <div
        className="ambient-glow bottom-0 left-1/3 h-[360px] w-[360px] bg-electric/20"
        style={{ opacity: 0.1 }}
      />
    </div>
  )
}
