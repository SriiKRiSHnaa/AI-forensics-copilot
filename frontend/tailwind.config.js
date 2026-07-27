/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Custom dark forensic theme palette
        brand: {
          dark: "#0a0f1d",
          card: "#121829",
          border: "#1e293b",
          accent: "#38bdf8",
          cyber: "#00f0ff",
        }
      }
    },
  },
  plugins: [],
}
