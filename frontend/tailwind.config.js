/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        clinical: {
          bg: '#F5F8F5',
          card: '#FFFFFF',
          forest: '#174D3A',
          emerald: '#299D78',
          sage: '#DCECE3',
          muted: '#68756E',
          text: '#25312B',
          subtext: '#77827B',
          border: '#E5EBE6',
          amber: '#E8A34B',
          red: '#D9534F',
          success: '#299D78',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px 0 rgba(23, 77, 58, 0.05), 0 1px 2px -1px rgba(23, 77, 58, 0.04)',
      },
    },
  },
  plugins: [],
};

