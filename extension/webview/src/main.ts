import { createApp, ref } from 'vue';
import App from './App.vue';
import './styles.css';

// Access VS Code API injected in webview HTML
declare global { interface Window { __vscode__?: any } }

const app = createApp(App);
app.provide('vscode', window.__vscode__);
app.mount('#app');
console.log("Webview started");
