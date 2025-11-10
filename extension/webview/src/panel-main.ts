import { createApp } from 'vue';
import PanelApp from './PanelApp.vue';
import './styles.css';

declare global { interface Window { __vscode__?: any } }
createApp(PanelApp).provide('vscode', (window as any).__vscode__).mount('#app');
