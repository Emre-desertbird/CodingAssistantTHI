<script setup lang="ts">
import { inject } from 'vue';
const vscode = inject<any>('vscode');
const click = (type: 'run' | 'test' | 'chat' | 'applyAll') =>
  vscode?.postMessage({ type });
</script>

<template>
  <div class="topbar">
    <div class="tb-wrap">
      <button class="btn btn-lg" @click="click('run')">▶ Run</button>
      <button class="btn btn-lg" @click="click('test')">✓ Test</button>
      <button class="btn btn-lg" @click="click('chat')">💬 Chat w/ AI</button>
      <button class="btn btn-lg btn-primary" @click="click('applyAll')">✔ Apply All</button>
    </div>
  </div>
</template>
