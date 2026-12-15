import { fireEvent, render, screen } from "@testing-library/vue";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import DashboardView from "../features/dashboard/DashboardView.vue";
import { useAppStore } from "../stores/appStore";
import { useDashboardStore } from "../stores/dashboardStore";

describe("DashboardView", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("renders summary metrics, error breakdown, and toggles 24h missions", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const appStore = useAppStore();
    const dashStore = useDashboardStore();

    const mockSummary = {
      total_sessions: 4,
      oral_sessions: 3,
      written_sessions: 1,
      take2_completion_rate: 75,
      unique_practice_days: 3,
      last_session_date: "2026-12-14",
      error_breakdown: [
        { category: "particules" as const, count: 3 },
        { category: "registre" as const, count: 1 },
      ],
      missions: [
        {
          id: "m1",
          date: "2026-12-14",
          mode: "oral" as const,
          cluster_id: "supposition-ouidire",
          cluster_title: "Supposition & ouï-dire",
          mission_24h: "雨が降りそうだから傘を持っていく",
          mission_done: false,
        },
      ],
      missions_completed: 0,
      missions_total: 1,
      clusters_practiced: 2,
      clusters_total: 5,
    };

    vi.spyOn(appStore.api, "getDashboardSummary").mockResolvedValue(mockSummary);
    const toggleSpy = vi
      .spyOn(appStore.api, "toggleMission")
      .mockResolvedValue({ id: "m1", mission_done: true });

    dashStore.summary = mockSummary;
    render(DashboardView, { global: { plugins: [pinia] } });

    expect(screen.getByText("75%")).toBeTruthy();
    expect(screen.getByText("雨が降りそうだから傘を持っていく")).toBeTruthy();

    const checkbox = screen.getByRole("checkbox");
    await fireEvent.click(checkbox);
    expect(toggleSpy).toHaveBeenCalledWith("m1", true);
  });
});
