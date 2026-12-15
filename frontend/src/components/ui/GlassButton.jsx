import { forwardRef } from 'react'
import { Loader2 } from 'lucide-react'
import LiquidGlass, { GLASS } from './LiquidGlass'
import { cn } from '../../utils/cn'

const SIZES = {
  sm: 'min-h-[40px] gap-1.5 px-4 text-[13px]',
  md: 'min-h-[44px] gap-2 px-5 text-sm',
  lg: 'min-h-[52px] gap-2.5 px-6 text-[15px]',
  icon: 'h-11 w-11 justify-center p-0',
}

const TEXT = {
  light: 'text-[color:var(--glass-light-text)]',
  ink: 'text-[color:var(--glass-ink-text)]',
  night: 'text-[color:var(--glass-night-text)]',
}

/**
 * Liquid Glass button. A real <button> (or any component passed as `as`, such
 * as a router Link) wrapped in the project's glass material.
 *
 * Built on LiquidGlass (adapted from 21st.dev "Apple Tahoe Liquid Glass Button")
 * rather than a Radix Slot: the glass needs decorative layers inside the control,
 * which a Slot's single-child rule would break.
 *
 * - each instance gets its own SVG filter id (useId in LiquidGlass)
 * - decorative layers are aria-hidden and ignore the pointer
 * - refraction only in Chromium; elsewhere, or with reduced transparency, a
 *   frosted translucent fill
 * - press scale is dropped under reduced motion; hover only on hover-capable pointers
 * - `loading` keeps the label, adds a spinner, sets aria-busy and blocks clicks
 * - when rendered as a link, `disabled` maps to aria-disabled and leaves the tab order
 */
const GlassButton = forwardRef(function GlassButton(
  {
    as = 'button',
    tone = 'light',
    size = 'md',
    icon: Icon,
    iconPosition = 'end',
    loading = false,
    disabled = false,
    className,
    children,
    onClick,
    type,
    ...rest
  },
  ref,
) {
  const isNativeButton = as === 'button'
  const inactive = disabled || loading
  const preset = GLASS.button
  const icon = loading ? (
    <Loader2 size={size === 'lg' ? 17 : 15} className="animate-spin motion-reduce:animate-none" aria-hidden="true" />
  ) : Icon ? (
    <Icon size={size === 'lg' ? 17 : 15} aria-hidden="true" />
  ) : null

  const handleClick = (event) => {
    if (inactive) {
      event.preventDefault()
      return
    }
    onClick?.(event)
  }

  return (
    <LiquidGlass
      ref={ref}
      as={as}
      tone={tone}
      radius={size === 'icon' ? 999 : preset.radius}
      refraction={preset.refraction}
      bezel={preset.bezel}
      className={cn(
        'group inline-flex select-none items-center whitespace-nowrap font-display font-medium',
        'transition-[transform,filter] duration-150 ease-out',
        'focus-visible:outline-none focus-visible:[box-shadow:var(--glass-focus)]',
        'active:scale-[var(--glass-press-scale)] motion-reduce:active:scale-100',
        '[@media(hover:hover)]:hover:brightness-[1.06]',
        inactive && 'cursor-not-allowed opacity-55 active:scale-100',
        SIZES[size] ?? SIZES.md,
        TEXT[tone] ?? TEXT.light,
        className,
      )}
      {...(isNativeButton
        ? { type: type ?? 'button', disabled: inactive }
        : { 'aria-disabled': inactive || undefined, tabIndex: inactive ? -1 : rest.tabIndex })}
      aria-busy={loading || undefined}
      onClick={handleClick}
      {...rest}
    >
      {iconPosition === 'start' && icon}
      {children}
      {iconPosition === 'end' && size !== 'icon' && icon}
    </LiquidGlass>
  )
})

export default GlassButton
