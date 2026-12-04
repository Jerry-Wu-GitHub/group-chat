import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { fileURLToPath, URL } from 'node:url';

/**
 * Vite 构建配置。
 *
 * - `@` 别名指向 `src` 目录。
 * - 开发时把 `/api` 请求代理到本地 FastAPI 服务（默认 8080 端口）。
 * - 构建产物输出到 `dist`，由后端静态路由托管。
 */
export default defineConfig({
    plugins: [vue()],

    resolve: {
        alias: {
            '@': fileURLToPath(new URL('./src', import.meta.url)),
        },
    },

    server: {
        port: 5173,
        proxy: {
            '/api': {
                target: 'http://127.0.0.1:8080',
                changeOrigin: true,
            },
        },
    },

    build: {
        outDir: 'dist',
        sourcemap: false,
    },
});
