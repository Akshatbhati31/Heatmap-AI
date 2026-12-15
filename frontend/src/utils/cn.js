import { clsx } from 'clsx'
import { extendTailwindMerge } from 'tailwind-merge'

// Teach tailwind-merge the project's custom scale so a later class wins over an earlier one.
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      'font-size': [{ text: ['2xs'] }],
      shadow: [{ shadow: ['plate', 'float', 'press'] }],
    },
  },
})

export function cn(...inputs) {
  return twMerge(clsx(inputs))
}
