<template>
  <!-- Suggestions + Chat -->
  <div class="assistant col" style="padding:8px">
    <AssistantPanel />
  </div>
  <ChatBox />
</template>

<script lang="ts">
import AssistantPanel from './components/AssistantPanel.vue';
import ChatBox from './components/ChatBox.vue';
export default { components: { AssistantPanel, ChatBox } };
</script>
