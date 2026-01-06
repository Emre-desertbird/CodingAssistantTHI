import { createApp } from 'vue';
import RightApp from './RightApp.vue';
import './styles.css';
declare global { interface Window { __vscode__?: any } }
createApp(RightApp).provide('vscode', (window as any).__vscode__).mount('#app');
