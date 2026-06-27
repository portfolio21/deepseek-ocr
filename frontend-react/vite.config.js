import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Vite config for the React chat UI.
// The dev server runs on http://localhost:5173 and talks to the FastAPI
// backend directly (the backend already allows CORS). To point at a different
// backend, set VITE_API_BASE in a .env file (see .env.example).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    open: true, // open the browser automatically on `npm run dev`
  },
});
