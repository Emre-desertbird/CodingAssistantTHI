import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { resolve } from 'path';

export default defineConfig({
  plugins: [vue()],
  build: {
    outDir: '../media',
    emptyOutDir: true,
    rollupOptions: {
      input: {
        panel: resolve(__dirname, 'panel.html'),
        right: resolve(__dirname, 'rightview.html')
      },
      output: {
        // deterministic names per entry
        entryFileNames: (chunk) => {
          if (chunk.name === 'panel') return 'assets/panel.js';
          if (chunk.name === 'right') return 'assets/rightview.js';
          return 'assets/[name].js';
        },
        assetFileNames: (asset) => {
          if (asset.name?.endsWith('.css')) return 'assets/[name].css';
          return 'assets/[name][extname]';
        }
      }
    },
    cssCodeSplit: true
  }
});
