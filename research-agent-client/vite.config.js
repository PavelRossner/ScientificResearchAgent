import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
    plugins: [
        react()
    ],

    server: {
        port: 5173,


        proxy: {
            '/api': {
                target: 'http://127.0.0.1:5000',
                changeOrigin: true
            }
        }

        /*         proxy: {
                    '/api': {
                        target: 'https://localhost:7197',
                        changeOrigin: true,
                        secure: false
                    }
                } */
    }
})