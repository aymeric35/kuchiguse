export interface RubySegment {
  text: string;
  reading: string | null;
}

const KANJI_CHAR_RE = /[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff\u3005]/;
const HIRAGANA_CHAR_RE = /[\u3040-\u309f]/;

/**
 * Aligns okurigana / prefix hiragana in a Japanese word against its hiragana reading
 * so inline <ruby> furigana sits strictly above kanji characters (e.g. 降り/ふり -> 降(ふ)り,
 * 持っ/もっ -> 持(も)っ, 打ち合わせ/うちあわせ -> 打(う)ち合(あ)わせ).
 */
export function splitKanjiRuby(surface: string, reading: string): RubySegment[] {
  if (!surface || !reading || !KANJI_CHAR_RE.test(surface)) {
    return [{ text: surface, reading: null }];
  }

  const sChars = Array.from(surface);
  const rChars = Array.from(reading);

  // 1. Strip matching leading hiragana (e.g. お願い -> お + 願い)
  let sStart = 0;
  let rStart = 0;
  while (
    sStart < sChars.length &&
    rStart < rChars.length &&
    HIRAGANA_CHAR_RE.test(sChars[sStart]) &&
    sChars[sStart] === rChars[rStart]
  ) {
    sStart++;
    rStart++;
  }

  // 2. Strip matching trailing okurigana (e.g. 降り -> 降 + り, 持っ -> 持 + っ)
  let sEnd = sChars.length;
  let rEnd = rChars.length;
  while (
    sEnd > sStart &&
    rEnd > rStart &&
    HIRAGANA_CHAR_RE.test(sChars[sEnd - 1]) &&
    sChars[sEnd - 1] === rChars[rEnd - 1]
  ) {
    sEnd--;
    rEnd--;
  }

  const segments: RubySegment[] = [];
  if (sStart > 0) {
    segments.push({ text: sChars.slice(0, sStart).join(""), reading: null });
  }

  const coreSurface = sChars.slice(sStart, sEnd);
  const coreReading = rChars.slice(rStart, rEnd);

  if (coreSurface.length > 0) {
    // 3. Handle single internal kana bridge (e.g. 打ち合 / うちあ -> 打(う)ち合(あ))
    const middleAligned = alignInternalKana(coreSurface, coreReading);
    if (middleAligned) {
      segments.push(...middleAligned);
    } else if (coreReading.length > 0 && KANJI_CHAR_RE.test(coreSurface.join(""))) {
      segments.push({ text: coreSurface.join(""), reading: coreReading.join("") });
    } else {
      segments.push({ text: coreSurface.join(""), reading: null });
    }
  }

  if (sEnd < sChars.length) {
    segments.push({ text: sChars.slice(sEnd).join(""), reading: null });
  }

  return segments;
}

function alignInternalKana(sChars: string[], rChars: string[]): RubySegment[] | null {
  // Split coreSurface into alternating kanji runs and hiragana runs
  const runs: Array<{ text: string; isKana: boolean }> = [];
  for (const ch of sChars) {
    const isKana = HIRAGANA_CHAR_RE.test(ch);
    const prev = runs[runs.length - 1];
    if (prev && prev.isKana === isKana) {
      prev.text += ch;
    } else {
      runs.push({ text: ch, isKana });
    }
  }

  // Only split internally if there are at least 3 runs (kanji - kana - kanji)
  if (runs.length < 3) return null;

  const readingStr = rChars.join("");
  const out: RubySegment[] = [];
  let rPos = 0;

  for (let i = 0; i < runs.length; i++) {
    const run = runs[i];
    if (run.isKana) {
      if (!readingStr.startsWith(run.text, rPos)) return null;
      out.push({ text: run.text, reading: null });
      rPos += run.text.length;
    } else {
      const nextRun = runs[i + 1];
      if (!nextRun) {
        const rest = readingStr.slice(rPos);
        if (!rest) return null;
        out.push({ text: run.text, reading: rest });
        rPos = readingStr.length;
      } else {
        // Locate the next hiragana bridge strictly after at least 1 reading char
        const idx = readingStr.indexOf(nextRun.text, rPos + 1);
        if (idx === -1) return null;
        out.push({ text: run.text, reading: readingStr.slice(rPos, idx) });
        rPos = idx;
      }
    }
  }

  return rPos === readingStr.length ? out : null;
}
