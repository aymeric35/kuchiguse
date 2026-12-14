import { fireEvent, render, screen } from "@testing-library/vue";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";
import StepDraft1Written from "../features/written/StepDraft1Written.vue";
import { useClusterStore } from "../stores/clusterStore";
import { useSessionStore } from "../stores/sessionStore";

describe("StepDraft1Written", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("updates default register when switching written format and counts characters", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const clusterStore = useClusterStore();
    clusterStore.clusters = [
      {
        id: "supposition-ouidire",
        title: "Supposition & ouï-dire",
        level: "N4/N3",
        forms: ["〜そう", "〜みたい"],
        decision_rule: "Visual vs casual",
        sessions_count: 0,
        last_practiced: null,
      },
    ];
    clusterStore.selectedClusterId = "supposition-ouidire";

    const session = useSessionStore();
    session.mode = "written";

    render(StepDraft1Written, { global: { plugins: [pinia] } });

    expect(session.registerStyle).toBe("casual");

    await fireEvent.click(screen.getByRole("radio", { name: /Short Pro Email/i }));
    expect(session.writtenFormat).toBe("business-email");
    expect(session.registerStyle).toBe("business");

    const draftArea = screen.getByLabelText("Draft 1 (Japanese)");
    await fireEvent.update(draftArea, "お疲れ様です。");
    expect(screen.getByText(/7 chars/)).toBeTruthy();
  });
});
