import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { useAppStore } from "./appStore";
import type { Cluster, ClusterUpsertPayload } from "../shared/types/api";

export const useClusterStore = defineStore("clusters", () => {
  const appStore = useAppStore();

  const clusters = ref<Cluster[]>([]);
  const selectedClusterId = ref<string | null>(null);
  const loading = ref(false);

  const selectedCluster = computed<Cluster | null>(
    () => clusters.value.find((c) => c.id === selectedClusterId.value) ?? clusters.value[0] ?? null
  );

  async function fetchClusters() {
    loading.value = true;
    try {
      const data = await appStore.api.listClusters();
      clusters.value = data;
      if (data.length > 0 && !data.some((c) => c.id === selectedClusterId.value)) {
        selectedClusterId.value = data[0].id;
      }
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "Clusters");
    } finally {
      loading.value = false;
    }
  }

  function selectCluster(clusterId: string) {
    selectedClusterId.value = clusterId;
  }

  async function createCluster(payload: ClusterUpsertPayload) {
    const created = await appStore.api.createCluster(payload);
    await fetchClusters();
    selectedClusterId.value = created.id;
    return created;
  }

  async function updateCluster(clusterId: string, payload: ClusterUpsertPayload) {
    const updated = await appStore.api.updateCluster(clusterId, payload);
    await fetchClusters();
    selectedClusterId.value = updated.id;
    return updated;
  }

  async function deleteCluster(clusterId: string) {
    await appStore.api.deleteCluster(clusterId);
    await fetchClusters();
  }

  return {
    clusters,
    selectedClusterId,
    selectedCluster,
    loading,
    fetchClusters,
    selectCluster,
    createCluster,
    updateCluster,
    deleteCluster,
  };
});
