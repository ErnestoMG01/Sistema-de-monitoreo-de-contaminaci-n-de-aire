/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        aqi: {
          bueno: '#22c55e',
          moderado: '#eab308',
          alto: '#f97316',
          critico: '#ef4444',
          peligroso: '#a855f7'
        }
      }
    }
  },
  plugins: []
};
