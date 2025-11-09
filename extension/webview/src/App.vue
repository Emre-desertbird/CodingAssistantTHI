<script setup lang="ts">
</script>

<template>
  <div class="layout">
    <TopBar />
    <SideBar />
    <div class="content">
      <div class="card" style="height:100%">
        <em>Editor area</em>
      </div>
    </div>
    <AssistantPanel />
  </div>
  <ChatBox />
</template>

<script lang="ts">
import TopBar from './components/TopBar.vue';
import SideBar from './components/SideBar.vue';
import AssistantPanel from './components/AssistantPanel.vue';
import ChatBox from './components/ChatBox.vue';
export default { components: { TopBar, SideBar, AssistantPanel, ChatBox } };
</script>