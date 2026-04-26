export default {
  darkMode: "class",
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        slate: { 750: "#263346", 850: "#151e2e", 950: "#0b1120", 900: "#0f172a" },
        gold: { 400: "#c8aa6e", 500: "#a38a58" },
      },
      fontFamily: { 
        sans: ["Inter", "system-ui", "sans-serif"],
        outfit: ["Outfit", "sans-serif"]
      },
    },
  },
  plugins: [],
}

