import { fireEvent, render, screen } from "@testing-library/vue";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ClusterManagerView from "../features/clusters/ClusterManagerView.vue";
import { useAppStore } from "../stores/appStore";
import { useClusterStore } from "../stores/clusterStore";

describe("ClusterManagerView", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("opens creation form and calls createCluster with normalized forms", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const appStore = useAppStore();
    const clusterStore = useClusterStore();

    clusterStore.clusters = [
      {
        id: "supposition-ouidire",
        title: "Supposition & ouï-dire",
        level: "N4/N3",
        forms: ["〜そう", "〜らしい"],
        decision_rule: "Visual vs hearsay",
        sessions_count: 0,
        last_practiced: null,
      },
    ];

    const createSpy = vi.spyOn(appStore.api, "createCluster").mockResolvedValue({
      id: "obligation-advice",
      title: "Obligation & Advice",
      level: "N3",
      forms: ["〜べきだ", "〜ほうがいい"],
      decision_rule: "Moral duty vs practical advice",
      sessions_count: 0,
      last_practiced: null,
    });
    vi.spyOn(appStore.api, "listClusters").mockResolvedValue(clusterStore.clusters);

    render(ClusterManagerView, { global: { plugins: [pinia] } });

    await fireEvent.click(screen.getByTestId("new-cluster-btn"));
    await fireEvent.update(screen.getByLabelText(/Slug ID/i), "obligation-advice");
    await fireEvent.update(screen.getByLabelText(/^Title$/i), "Obligation & Advice");
    await fireEvent.update(screen.getByLabelText(/Level/i), "N3");
    await fireEvent.update(screen.getByLabelText(/Forms/i), "〜べきだ, 〜ほうがいい");
    await fireEvent.update(screen.getByLabelText(/Decision rule/i), "Moral duty vs practical advice");

    await fireEvent.click(screen.getByTestId("save-cluster-btn"));
    expect(createSpy).toHaveBeenCalledWith({
      id: "obligation-advice",
      title: "Obligation & Advice",
      level: "N3",
      forms: ["〜べきだ", "〜ほうがいい"],
      decision_rule: "Moral duty vs practical advice",
    });
  });
});
