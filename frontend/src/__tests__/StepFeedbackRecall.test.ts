import { fireEvent, render, screen } from "@testing-library/vue";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";
import StepFeedbackRecall from "../features/feedback/StepFeedbackRecall.vue";
import { useSessionStore } from "../stores/sessionStore";

describe("StepFeedbackRecall", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("strictly hides all corrections during Blind Take 2 and displays side-by-side comparison after", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const session = useSessionStore();
    session.mode = "written";
    session.take1Text = "今日雨は降ると思います。";
    session.feedback = {
      structure_errors: [
        {
          original: "雨は降ると思います",
          corrected: "雨が降りそうです",
          reason: "Direct visual cue requires そう.",
        },
      ],
      native_version: "もうすぐ雨が降りそうだから、傘を持っていこう。",
      missed_opportunities: ["Use 〜そう for direct observation."],
      take2_keywords: ["もうすぐ雨が降りそう", "傘を持っていこう"],
      error_categories: ["choix-nuance", "particules"],
      suggested_mission: "もうすぐ雨が降りそうだから傘を持っていく",
      register_notes: "Keep casual endings consistent.",
    };

    render(StepFeedbackRecall, { global: { plugins: [pinia] } });

    // Mode A: Consultation shows native version & corrections
    expect(screen.getByTestId("feedback-consult-view")).toBeTruthy();
    expect(screen.getByText("もうすぐ雨が降りそうだから、傘を持っていこう。")).toBeTruthy();
    expect(screen.getByText("Keep casual endings consistent.")).toBeTruthy();

    // Switch to Blind Recall Mode
    await fireEvent.click(screen.getByTestId("start-blind-recall-btn"));

    // Mode B: Correction MUST be completely absent from DOM; keywords remain visible
    expect(screen.queryByTestId("feedback-consult-view")).toBeNull();
    expect(screen.queryByTestId("native-version-text")).toBeNull();
    expect(screen.getByTestId("blind-recall-view")).toBeTruthy();
    expect(screen.getByText("もうすぐ雨が降りそう")).toBeTruthy();
    expect(screen.getByText("傘を持っていこう")).toBeTruthy();

    // Enter blind Rewrite 2 and open Comparison
    const textarea = screen.getByLabelText(/Rewrite 2/i);
    await fireEvent.update(textarea, "もうすぐ雨が降りそうだから傘を持っていくよ。");
    await fireEvent.click(screen.getByTestId("open-comparison-btn"));

    // Mode C: Side-by-side comparison shows all 3 columns
    expect(screen.getByTestId("comparison-view")).toBeTruthy();
    expect(screen.getByText("今日雨は降ると思います。")).toBeTruthy();
    expect(screen.getByText("もうすぐ雨が降りそうだから傘を持っていくよ。")).toBeTruthy();
    expect(screen.getByText("もうすぐ雨が降りそうだから、傘を持っていこう。")).toBeTruthy();
  });
});
