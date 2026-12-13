import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const target = process.env.AGROSLED_API_TARGET || "http://127.0.0.1:8000";
const proxy = Object.fromEntries(
  ["/api", "/admin", "/static"].map((path) => [path, { target }]),
);

export default defineConfig({ plugins: [react()], server: { proxy }, preview: { proxy } });
