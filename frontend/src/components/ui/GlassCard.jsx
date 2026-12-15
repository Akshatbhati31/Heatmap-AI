import { cn } from '../../utils/cn'

export default function GlassCard({
  children,
  className,
  as: Tag = 'div',
  interactive = false,
  ...props
}) {
  return (
    <Tag
      className={cn(
        'glass-card',
        interactive && 'glass-card-interactive',
        className,
      )}
      {...props}
    >
      {children}
    </Tag>
  )
}
