import { defineStore } from "pinia";
import { ref } from "vue";
import { useAppStore } from "./appStore";
import type { DashboardSummary } from "../shared/types/api";

export const useDashboardStore = defineStore("dashboard", () => {
  const appStore = useAppStore();
  const summary = ref<DashboardSummary | null>(null);
  const loading = ref(false);

  async function fetchSummary() {
    loading.value = true;
    try {
      summary.value = await appStore.api.getDashboardSummary();
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "Dashboard");
    } finally {
      loading.value = false;
    }
  }

  async function toggleMission(entryId: string, done: boolean) {
    try {
      await appStore.api.toggleMission(entryId, done);
      await fetchSummary();
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "Missions");
    }
  }

  return {
    summary,
    loading,
    fetchSummary,
    toggleMission,
  };
});
