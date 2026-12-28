import {defineConfig} from "vite"

export default defineConfig({
  publicDir: "static",
  server: {
    host: "127.0.0.1",
    fs: {deny:[".env", ".env.*", "**/.git/**", "**/data/**", "**/cloud-data/**", "**/output/**", "**/tmp/**", "**/models/**", "**/.venv/**", "**/*.sqlite3*"]},
    proxy: {"/api": "http://127.0.0.1:8371"},
  },
  build: {target: "es2020"},
})
