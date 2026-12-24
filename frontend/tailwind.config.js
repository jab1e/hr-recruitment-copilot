/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#F0FDFA",
          100: "#CCFBF1",
          200: "#99F6E4",
          300: "#5EEAD4",
          400: "#2DD4BF",
          500: "#14B8A6",
          600: "#0F766E",
          700: "#115E59",
          800: "#134E4A",
          900: "#0B3B38",
          950: "#042F2E",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(23, 23, 21, 0.04), 0 1px 3px rgba(23, 23, 21, 0.02)",
        "card-hover": "0 4px 12px rgba(23, 23, 21, 0.06), 0 1px 3px rgba(23, 23, 21, 0.03)",
        drawer: "-8px 0 32px rgba(23, 23, 21, 0.12)",
      },
    },
  },
  plugins: [],
};
