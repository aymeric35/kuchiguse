import { fireEvent, render, screen } from "@testing-library/vue";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AlertBanners from "../components/AlertBanners.vue";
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

  it("checks for desktop updates, renders available update banner, and installs on click", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const appStore = useAppStore();

    // 1. Up-to-date check
    render(SettingsView, { global: { plugins: [pinia] } });
    await fireEvent.click(screen.getByTestId("check-updates-btn"));
    expect(await screen.findByTestId("updates-up-to-date-badge")).toBeTruthy();

    // 2. Update available check + banner + install trigger
    vi.spyOn(appStore.api, "checkForAppUpdate").mockResolvedValueOnce({
      currentVersion: "3.1.0",
      version: "3.2.0",
      body: "New features",
    });
    const installSpy = vi
      .spyOn(appStore.api, "installAppUpdate")
      .mockImplementationOnce(async (onProgress) => {
        onProgress({ downloadedBytes: 50, totalBytes: 100, percent: 50 });
        onProgress({ downloadedBytes: 100, totalBytes: 100, percent: 100 });
      });

    await fireEvent.click(screen.getByTestId("check-updates-btn"));
    expect(await screen.findByTestId("updates-available-badge")).toBeTruthy();

    render(AlertBanners, { global: { plugins: [pinia] } });
    expect(screen.getByTestId("update-available-banner").textContent).toContain("v3.2.0");

    await fireEvent.click(screen.getByTestId("banner-install-update-btn"));
    expect(installSpy).toHaveBeenCalledTimes(1);
    expect(appStore.updateProgress?.percent).toBe(100);
  });

  it("silently ignores network failures during background startup update check", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const appStore = useAppStore();

    vi.spyOn(appStore.api, "checkForAppUpdate").mockRejectedValueOnce(new Error("Offline"));
    await appStore.checkForUpdates({ silent: true });

    expect(appStore.updateStatus).toBe("idle");
    expect(appStore.updateError).toBeNull();
  });
});
