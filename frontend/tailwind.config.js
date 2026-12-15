/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        obsidian: '#080A0D',
        graphite: '#14181E',
        titanium: '#292F38',
        steel: '#3A424D',
        porcelain: '#F2F5F7',
        mist: '#A7B0BC',
        ink: {
          950: '#080A0D',
          900: '#0B0E12',
          850: '#101318',
          800: '#14181E',
          700: '#1B2027',
        },
        midnight: '#0D1015',
        thermal: {
          200: '#FFD5C6',
          300: '#FFB59B',
          400: '#FF8E66',
          500: '#FF693D',
          600: '#E5542B',
          700: '#C2431F',
        },
        ember: '#E5462B',
        frost: {
          200: '#C2F0E8',
          300: '#8FE3D3',
          400: '#5DD6C1',
          500: '#36C8AE',
          600: '#2AA794',
        },
        electric: '#7FA8C9',
        cooling: '#36C8AE',
      },
      fontFamily: {
        display: ['Geist', 'Inter', 'sans-serif'],
        sans: ['Inter', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      boxShadow: {
        glass:
          'inset 0 1px 0 rgba(255,255,255,0.08), 0 24px 70px -34px rgba(0,0,0,0.85)',
        lift: '0 30px 90px -48px rgba(0,0,0,0.95)',
        thermal: '0 0 70px -24px rgba(255,105,61,0.5)',
        cool: '0 0 70px -24px rgba(54,200,174,0.42)',
        glow: '0 0 60px -18px rgba(54,200,174,0.35)',
        card: '0 30px 90px -50px rgba(0, 0, 0, 0.95)',
      },
      backgroundImage: {
        'grid-fade':
          'linear-gradient(rgba(242, 245, 247, 0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(242, 245, 247, 0.045) 1px, transparent 1px)',
        'atlas-line':
          'linear-gradient(90deg, transparent, rgba(255,105,61,0.55), rgba(54,200,174,0.55), transparent)',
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
