/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{vue,js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        'bg-dark': '#080a14',
        'glass-bg': 'rgba(20, 25, 45, 0.5)',
        'text-white': '#ffffff',
        'text-dim': '#8a95b3',
      },
    },
  },
  plugins: [],
}
