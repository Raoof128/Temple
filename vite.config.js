import { defineConfig } from 'vite';

// Relative base, so dist/ can be served from any folder. Panoramas and textures come from public/ as they are.
export default defineConfig({
  base: './',
  build: { target: 'es2022', chunkSizeWarningLimit: 1500 },
});
