import { useCountUp } from '../../hooks/useCountUp'

export default function AnimatedValue({ value, decimals = 0, className }) {
  const display = useCountUp(value, { decimals })
  return <span className={className}>{display}</span>
}
