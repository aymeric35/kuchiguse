import { fireEvent, render, screen, waitFor } from "@testing-library/vue";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";
import JapaneseText from "../components/JapaneseText.vue";
import { splitKanjiRuby } from "../shared/japanese/ruby";
import { useAppStore } from "../stores/appStore";

describe("JapaneseText kanji reading lookup", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("reveals hiragana reading and dictionary base form on kanji hover and focus", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);

    render(JapaneseText, {
      props: { text: "電車の遅延のせいで、約束の時間に遅れちゃった。" },
      global: { plugins: [pinia] },
    });

    const tokens = await waitFor(() => {
      const found = screen.getAllByTestId("kanji-token");
      expect(found.length).toBeGreaterThanOrEqual(5);
      return found;
    });

    // Furigana should be hidden by default (non-spoiler mode)
    expect(screen.queryByTestId("kanji-tooltip")).toBeNull();

    // Hover on 遅延 -> shows ちえん
    const chienToken = tokens.find((el) => el.textContent?.includes("遅延"));
    expect(chienToken).toBeTruthy();
    await fireEvent.mouseEnter(chienToken!);
    const tooltip1 = await screen.findByTestId("kanji-tooltip");
    expect(tooltip1.textContent).toContain("ちえん");

    await fireEvent.mouseLeave(chienToken!);
    expect(screen.queryByTestId("kanji-tooltip")).toBeNull();

    // Focus on conjugated 遅れ -> shows おくれ + base form 遅れる (おくれる)
    const okureToken = tokens.find((el) => el.textContent?.includes("遅れ"));
    expect(okureToken).toBeTruthy();
    await fireEvent.focus(okureToken!);
    const tooltip2 = await screen.findByTestId("kanji-tooltip");
    expect(tooltip2.textContent).toContain("おくれ");
    expect(tooltip2.textContent).toContain("遅れる");
    expect(tooltip2.textContent).toContain("おくれる");
  });

  it("renders okurigana-aligned inline ruby furigana when global showFurigana is enabled", async () => {
    const pinia = createPinia();
    setActivePinia(pinia);
    const appStore = useAppStore();
    appStore.setShowFurigana(true);

    const { container } = render(JapaneseText, {
      props: { text: "電車が遅れた。" },
      global: { plugins: [pinia] },
    });

    await waitFor(() => {
      const rts = Array.from(container.querySelectorAll("ruby rt")).map((el) => el.textContent);
      expect(rts).toContain("でんしゃ");
      // Trailing okurigana れ is kept outside <ruby>, so only おく sits above 遅
      expect(rts).toContain("おく");
    });

    expect(splitKanjiRuby("降り", "ふり")).toEqual([
      { text: "降", reading: "ふ" },
      { text: "り", reading: null },
    ]);
    expect(splitKanjiRuby("持っ", "もっ")).toEqual([
      { text: "持", reading: "も" },
      { text: "っ", reading: null },
    ]);
    expect(splitKanjiRuby("打ち合わせ", "うちあわせ")).toEqual([
      { text: "打", reading: "う" },
      { text: "ち", reading: null },
      { text: "合", reading: "あ" },
      { text: "わせ", reading: null },
    ]);
  });
});
