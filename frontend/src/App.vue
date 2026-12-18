<script setup lang="ts">
import { onMounted } from "vue";
import TopBar from "./components/TopBar.vue";
import AlertBanners from "./components/AlertBanners.vue";
import StepperNav from "./components/StepperNav.vue";
import StepDrill from "./features/drill/StepDrill.vue";
import StepTake1Oral from "./features/oral/StepTake1Oral.vue";
import StepDraft1Written from "./features/written/StepDraft1Written.vue";
import StepFeedbackRecall from "./features/feedback/StepFeedbackRecall.vue";
import StepMissionExport from "./features/export/StepMissionExport.vue";
import DashboardView from "./features/dashboard/DashboardView.vue";
import ClusterManagerView from "./features/clusters/ClusterManagerView.vue";
import SettingsView from "./features/settings/SettingsView.vue";
import { useAppStore } from "./stores/appStore";
import { useClusterStore } from "./stores/clusterStore";
import { useSessionStore } from "./stores/sessionStore";
import { useI18n } from "./shared/i18n/useI18n";

const appStore = useAppStore();
const clusterStore = useClusterStore();
const sessionStore = useSessionStore();
const { msg } = useI18n();

onMounted(async () => {
  document.documentElement.lang = appStore.lang;
  await Promise.all([
    appStore.loadConfigStatus(),
    appStore.loadAppVersion(),
    clusterStore.fetchClusters(),
  ]);
  if (appStore.api.isNativeDesktop) {
    void appStore.checkForUpdates({ silent: true });
  }
});
</script>

<template>
  <a href="#main-content" class="skip-link">{{ msg.skipToContent }}</a>
  <div class="app-shell">
    <TopBar />
    <AlertBanners />

    <main id="main-content" tabindex="-1">
      <template v-if="appStore.activeView === 'practice'">
        <StepperNav />
        <StepDrill v-if="sessionStore.currentStep === 1" />
        <StepTake1Oral
          v-else-if="sessionStore.currentStep === 2 && sessionStore.mode === 'oral'"
        />
        <StepDraft1Written
          v-else-if="sessionStore.currentStep === 2 && sessionStore.mode === 'written'"
        />
        <StepFeedbackRecall v-else-if="sessionStore.currentStep === 3" />
        <StepMissionExport v-else-if="sessionStore.currentStep === 4" />
      </template>

      <DashboardView v-else-if="appStore.activeView === 'dashboard'" />
      <ClusterManagerView v-else-if="appStore.activeView === 'clusters'" />
      <SettingsView v-else-if="appStore.activeView === 'settings'" />
    </main>
  </div>
</template>
