/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['Newsreader', 'Georgia', 'serif'],
        ui:      ['Plus Jakarta Sans', 'system-ui', 'sans-serif'],
      },
      colors: {
        page:    '#FAF8F5',
        surface: '#FFFFFF',
        muted:   '#F4EFEA',
        soft:    '#FFFCF8',
        brand: {
          50:  '#FFF4EF',
          100: '#F8DDD3',
          200: '#EFBFB0',
          500: '#C46D58',
          600: '#B45F4B',
          700: '#944735',
        },
        success: {
          50:  '#F0FBF6',
          100: '#D4F1E3',
          600: '#2F7D62',
          700: '#236150',
        },
        warning: {
          50:  '#FFFBEB',
          100: '#FEF3C7',
          600: '#B7791F',
          700: '#92610E',
        },
        danger: {
          50:  '#FFF3F2',
          100: '#FFE2E0',
          600: '#B42318',
          700: '#8E1B13',
        },
        ink: {
          900: '#1C1917',
          700: '#6F665F',
          500: '#8A817A',
          400: '#A79E97',
          300: '#D8CEC4',
          200: '#E8E0D8',
          100: '#F4EFEA',
        },
      },
      borderRadius: {
        xs:   '6px',
        sm:   '10px',
        md:   '14px',
        lg:   '20px',
        xl:   '28px',
        full: '9999px',
      },
      boxShadow: {
        xs:    '0 1px 2px rgba(28,25,23,.04)',
        sm:    '0 1px 3px rgba(28,25,23,.06),0 1px 2px rgba(28,25,23,.04)',
        md:    '0 4px 12px rgba(28,25,23,.08),0 2px 4px rgba(28,25,23,.04)',
        lg:    '0 12px 32px rgba(28,25,23,.10),0 4px 8px rgba(28,25,23,.05)',
        brand: '0 8px 20px rgba(196,109,88,.22)',
      },
      maxWidth: {
        content: '1400px',
      },
    },
  },
  plugins: [],
}
