import { cn } from '../../utils/cn'

export default function Panel({
  children,
  className,
  as: Tag = 'div',
  interactive = false,
  ...props
}) {
  return (
    <Tag
      className={cn('panel', interactive && 'glass-card-interactive', className)}
      {...props}
    >
      {children}
    </Tag>
  )
}
