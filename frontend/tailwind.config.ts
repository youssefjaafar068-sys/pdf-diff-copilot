import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-arabic)", "system-ui", "sans-serif"],
      },
      colors: {
        brand: {
          50: "#ecfdf5",
          100: "#d1fae5",
          200: "#a7f3d0",
          500: "#10b981",
          600: "#0f6b4f",
          700: "#0b5540",
          900: "#063528",
        },
        ink: "#0f172a",
      },
      boxShadow: {
        card: "0 1px 2px rgba(15,23,42,.04), 0 8px 30px rgba(15,23,42,.06)",
      },
    },
  },
  plugins: [],
};

export default config;
