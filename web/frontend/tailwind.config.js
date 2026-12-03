/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        serif: ['"Playfair Display"', "Georgia", "serif"],
        body: ['"Lora"', "Georgia", "serif"],
        sans: ['"Inter"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      colors: {
        newsprint: {
          bg: "#F9F9F7",
          ink: "#111111",
          muted: "#E5E5E0",
          red: "#CC0000",
        },
      },
    },
  },
  plugins: [],
};
