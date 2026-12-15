/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: {
          950: '#030509',
          900: '#060a11',
          850: '#080d17',
          800: '#0b1220',
          700: '#111b2c',
        },
        midnight: '#08111f',
        thermal: {
          300: '#ffb27d',
          400: '#ff8a4c',
          500: '#ff6b35',
          600: '#ed4e22',
        },
        ember: '#ff3d2e',
        frost: {
          300: '#7dd3fc',
          400: '#38d9f5',
          500: '#22d3ee',
        },
        electric: '#3b82f6',
        cooling: '#34d399',
      },
      fontFamily: {
        display: ['"Space Grotesk"', 'sans-serif'],
        sans: ['Inter', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 60px -18px rgba(34, 211, 238, 0.45)',
        thermal: '0 0 70px -20px rgba(255, 107, 53, 0.55)',
        card: '0 30px 90px -50px rgba(0, 0, 0, 0.95)',
      },
      backgroundImage: {
        'grid-fade':
          'linear-gradient(rgba(125, 211, 252, 0.055) 1px, transparent 1px), linear-gradient(90deg, rgba(125, 211, 252, 0.055) 1px, transparent 1px)',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-10px)' },
        },
        'pulse-glow': {
          '0%, 100%': { opacity: '0.45', transform: 'scale(1)' },
          '50%': { opacity: '0.8', transform: 'scale(1.04)' },
        },
        shimmer: {
          '0%': { backgroundPosition: '200% 0' },
          '100%': { backgroundPosition: '-200% 0' },
        },
        scan: {
          '0%': { transform: 'translateY(-20%)', opacity: '0' },
          '20%': { opacity: '0.6' },
          '80%': { opacity: '0.35' },
          '100%': { transform: 'translateY(120%)', opacity: '0' },
        },
      },
      animation: {
        float: 'float 7s ease-in-out infinite',
        'pulse-glow': 'pulse-glow 5s ease-in-out infinite',
        shimmer: 'shimmer 2.4s linear infinite',
        scan: 'scan 7s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
