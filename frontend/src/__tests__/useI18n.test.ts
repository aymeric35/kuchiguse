import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";
import { useAppStore } from "../stores/appStore";
import { useI18n } from "../shared/i18n/useI18n";
import { formatMMSS } from "../shared/audio/useAudioRecorder";

describe("i18n & audio helpers", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("switches cleanly between EN and FR and formats Obsidian task lines", () => {
    const app = useAppStore();
    const { clusterTitle, formatTaskLine } = useI18n();

    const cluster = {
      id: "supposition-ouidire",
      title: "Supposition & ouï-dire",
      level: "N4/N3",
      forms: ["〜そう"],
      decision_rule: "Rule",
      sessions_count: 0,
      last_practiced: null,
    };

    app.setLang("en");
    expect(clusterTitle(cluster)).toBe("Supposition & Hearsay");
    expect(formatTaskLine("雨が降りそう")).toBe("- [ ] Use « 雨が降りそう » in a real conversation");

    app.setLang("fr");
    expect(clusterTitle(cluster)).toBe("Supposition & ouï-dire");
    expect(formatTaskLine("雨が降りそう")).toBe(
      "- [ ] Placer « 雨が降りそう » dans une vraie conversation"
    );
  });

  it("formats MM:SS countdown cleanly", () => {
    expect(formatMMSS(90)).toBe("01:30");
    expect(formatMMSS(5)).toBe("00:05");
    expect(formatMMSS(-3)).toBe("00:00");
  });
});
