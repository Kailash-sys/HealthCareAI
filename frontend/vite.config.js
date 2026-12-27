import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icon-192.svg', 'icon-512.svg', 'offline.html'],
      manifest: {
        name: 'ArogyaSetu AI — Healthcare Companion',
        short_name: 'ArogyaSetu',
        description: 'Accessible Healthcare AI Platform for Patients, Doctors, and Caregivers',
        theme_color: '#0f766e',
        background_color: '#f8fafc',
        display: 'standalone',
        start_url: '/',
        icons: [
          {
            src: '/icon-192.svg',
            sizes: '192x192',
            type: 'image/svg+xml',
            purpose: 'any'
          },
          {
            src: '/icon-512.svg',
            sizes: '512x512',
            type: 'image/svg+xml',
            purpose: 'any maskable'
          }
        ]
      },
      workbox: {
        // Cache ONLY static app shell assets; NEVER cache API responses, auth tokens, or medical records
        globPatterns: ['**/*.{js,css,html,svg,png,ico}'],
        navigateFallback: '/offline.html',
        navigateFallbackDenylist: [/^\/api/, /^\/auth/, /^\/patient/, /^\/medicine/],
        runtimeCaching: []
      }
    })
  ],
  server: {
    port: 5173
  }
})
