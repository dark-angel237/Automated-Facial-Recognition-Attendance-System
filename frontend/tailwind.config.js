/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#1E1B2E',
        accent: '#7C3AED',
        success: '#059669',
        warning: '#D97706',
        danger: '#DC2626',
        background: '#F7F6FB',
        surface: '#FFFFFF',
        border: '#E4E2F0',
        text: {
          primary: '#0F0D1A',
          secondary: '#6B6785',
        },
        sidebar: {
          DEFAULT: '#1E1B2E',
          text: '#C4B5FD',
          active: '#2D2447',
        },
        afras: {
          50: '#F5F3FF',
          100: '#EDE9FE',
          500: '#7C3AED',
          600: '#1E1B2E',
          700: '#6D28D9',
          900: '#1E1B2E',
        },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 3px rgba(0,0,0,0.08)',
      },
      borderRadius: {
        card: '12px',
        control: '8px',
      },
      keyframes: {
        shimmer: {
          '100%': { transform: 'translateX(100%)' },
        },
        scan: {
          '0%, 100%': { transform: 'translateY(-45%)', opacity: '0.45' },
          '50%': { transform: 'translateY(45%)', opacity: '1' },
        },
      },
      animation: {
        shimmer: 'shimmer 1.5s infinite',
        scan: 'scan 2.2s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
