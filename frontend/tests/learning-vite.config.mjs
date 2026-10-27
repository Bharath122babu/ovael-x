import { defineConfig } from 'vite';
export default defineConfig({ server: { host:'127.0.0.1',port:58817,strictPort:true,proxy:{
  '/v1':{target:'http://127.0.0.1:58816',changeOrigin:true},
  '/fixture-stats':{target:'http://127.0.0.1:58816',changeOrigin:true},
}}});
