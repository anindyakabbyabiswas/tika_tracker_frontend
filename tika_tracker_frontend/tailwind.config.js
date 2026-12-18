import animate from 'tailwindcss-animate'

/** @type {import('tailwindcss').Config} */
// Palette (CLAUDE.md "Design"): navy #0A2A4F, blue #1B6FD1, green #1FA971, light blue #A9D3F5, background #F3F8FC.
// shadcn/ui reads the hsl(var(--...)) tokens defined in src/shadcn.css (light and [data-theme="dark"]).
export default {
  darkMode: ['selector', '[data-theme="dark"]'],
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: '#0A2A4F', blue: '#1B6FD1', mint: '#1FA971', pale: '#F3F8FC',
        border: 'hsl(var(--border))', input: 'hsl(var(--input))', ring: 'hsl(var(--ring))',
        background: 'hsl(var(--background))', foreground: 'hsl(var(--foreground))',
        primary: { DEFAULT: 'hsl(var(--primary))', foreground: 'hsl(var(--primary-foreground))' },
        secondary: { DEFAULT: 'hsl(var(--secondary))', foreground: 'hsl(var(--secondary-foreground))' },
        destructive: { DEFAULT: 'hsl(var(--destructive))', foreground: 'hsl(var(--destructive-foreground))' },
        success: { DEFAULT: 'hsl(var(--success))', foreground: 'hsl(var(--success-foreground))' },
        muted: { DEFAULT: 'hsl(var(--muted))', foreground: 'hsl(var(--muted-foreground))' },
        accent: { DEFAULT: 'hsl(var(--accent))', foreground: 'hsl(var(--accent-foreground))' },
        popover: { DEFAULT: 'hsl(var(--popover))', foreground: 'hsl(var(--popover-foreground))' },
        card: { DEFAULT: 'hsl(var(--card))', foreground: 'hsl(var(--card-foreground))' },
      },
      // shadcn's bare `border` uses the palette border, not Tailwind's default grey (visible in dark mode).
      borderColor: { DEFAULT: 'hsl(var(--border))' },
      borderRadius: { lg: 'var(--radius)', md: 'calc(var(--radius) - 2px)', sm: 'calc(var(--radius) - 4px)' },
      fontFamily: { sans: ['Montserrat', 'Noto Sans Bengali', 'sans-serif'] },
    },
  },
  plugins: [animate],
}
