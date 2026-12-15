/** @type {import('tailwindcss').Config} */
// "Survey Plate" design system. See docs/DESIGN_SYSTEM.md.
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        plaster: { DEFAULT: '#E8EBE9', 2: '#DFE3E1', 3: '#D3D9D7' },
        paper: '#F6F7F6',
        ink: { DEFAULT: '#11181B', 2: '#384347', 3: '#56636A', 4: '#8A9497' },
        line: { DEFAULT: '#C9D0CE', soft: '#DAE0DE' },
        night: {
          DEFAULT: '#0E1417',
          2: '#151D21',
          3: '#1E282D',
          line: '#2C383D',
          text: '#E6ECEA',
          muted: '#9AA8AC',
        },
        heat: {
          critical: '#B42E1C',
          high: '#D9622A',
          moderate: '#D6A23A',
          low: '#5A8C84',
        },
        'heat-ink': {
          critical: '#9C2616',
          high: '#A2461A',
          moderate: '#76540F',
          low: '#356159',
        },
        cool: { DEFAULT: '#0F6E62', ink: '#0B5A50', soft: '#D3E6E0', bright: '#7CC9B6' },
        veg: '#3E7247',
        vermilion: '#C8401F',
      },
      fontFamily: {
        display: ['Archivo', 'system-ui', 'sans-serif'],
        sans: ['Archivo', 'system-ui', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'monospace'],
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
      },
      boxShadow: {
        plate: '0 1px 0 rgba(17,24,27,0.04), 0 12px 32px -24px rgba(17,24,27,0.35)',
        float: '0 1px 1px rgba(17,24,27,0.06), 0 18px 44px -22px rgba(17,24,27,0.45)',
        press: 'inset 0 1px 2px rgba(17,24,27,0.18)',
      },
      transitionTimingFunction: {
        out: 'cubic-bezier(0.16, 1, 0.3, 1)',
      },
    },
  },
  plugins: [],
}
