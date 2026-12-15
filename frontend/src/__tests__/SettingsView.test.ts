import { fireEvent, render, screen } from "@testing-library/vue";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import SettingsView from "../features/settings/SettingsView.vue";
import { useAppStore } from "../stores/appStore";

describe("SettingsView", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("loads Whisper catalog, saves Gemini settings, and triggers model download", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const appStore = useAppStore();

    const saveSpy = vi.spyOn(appStore.api, "saveSettings");
    const dlSpy = vi.spyOn(appStore.api, "downloadWhisperModel");

    render(SettingsView, { global: { plugins: [pinia] } });

    const apiInput = await screen.findByLabelText(/Google AI Studio API Key/i);
    await fireEvent.update(apiInput, "AIza-fake-test-key");
    await fireEvent.click(screen.getByTestId("save-settings-btn"));

    expect(saveSpy).toHaveBeenCalled();
    expect(await screen.findByTestId("settings-saved-badge")).toBeTruthy();

    const downloadBtn = await screen.findByTestId("download-whisper-btn");
    await fireEvent.click(downloadBtn);
    expect(dlSpy).toHaveBeenCalled();
  });
});
