import { onUnmounted, ref } from "vue";

export interface RecordedAudioResult {
  blob: Blob;
  mimeType: string;
  extension: string;
  objectUrl: string;
}

function pickSupportedMimeType(): string {
  if (typeof MediaRecorder === "undefined") return "";
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/mp4",
  ];
  for (const mime of candidates) {
    if (MediaRecorder.isTypeSupported(mime)) return mime;
  }
  return "";
}

/**
 * Decodes any browser MediaRecorder Blob into exact 16kHz mono Float32 PCM samples
 * using standard Web Audio API (OfflineAudioContext), eliminating any ffmpeg requirement.
 */
export async function decodeBlobTo16kMonoPcm(blob: Blob): Promise<number[]> {
  const arrayBuffer = await blob.arrayBuffer();
  const AudioCtxCtor =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtxCtor) {
    throw new Error("Web Audio API is unavailable in this environment.");
  }

  const audioCtx = new AudioCtxCtor();
  try {
    const decoded = await audioCtx.decodeAudioData(arrayBuffer.slice(0));
    const targetRate = 16000;
    const targetLength = Math.max(1, Math.ceil(decoded.duration * targetRate));
    const offline = new OfflineAudioContext(1, targetLength, targetRate);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start(0);
    const rendered = await offline.startRendering();
    return Array.from(rendered.getChannelData(0));
  } finally {
    await audioCtx.close().catch(() => {});
  }
}

export function useAudioRecorder(maxSeconds: number) {
  const isRecording = ref(false);
  const remainingSeconds = ref(maxSeconds);
  const levelPercent = ref(0);
  const error = ref<string | null>(null);

  let mediaRecorder: MediaRecorder | null = null;
  let stream: MediaStream | null = null;
  let audioCtx: AudioContext | null = null;
  let rafId: number | null = null;
  let timerId: ReturnType<typeof setInterval> | null = null;
  let chunks: Blob[] = [];
  let onCompleteCallback: ((result: RecordedAudioResult) => void) | null = null;

  function clearTimersAndMedia() {
    if (timerId !== null) {
      clearInterval(timerId);
      timerId = null;
    }
    if (rafId !== null) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
    if (audioCtx) {
      audioCtx.close().catch(() => {});
      audioCtx = null;
    }
    if (stream) {
      stream.getTracks().forEach((tr) => tr.stop());
      stream = null;
    }
    levelPercent.value = 0;
  }

  async function start(onComplete: (result: RecordedAudioResult) => void) {
    error.value = null;
    onCompleteCallback = onComplete;

    if (!navigator.mediaDevices?.getUserMedia) {
      error.value =
        "Microphone capture is unavailable in this environment. Allow microphone access or use Demo Mode.";
      return;
    }

    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      error.value =
        "Microphone permission denied or no microphone detected. Allow mic access or use Demo Mode.";
      return;
    }

    const mimeType = pickSupportedMimeType();
    try {
      mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    } catch (err) {
      clearTimersAndMedia();
      error.value = err instanceof Error ? err.message : "Unable to start MediaRecorder.";
      return;
    }

    chunks = [];
    mediaRecorder.ondataavailable = (ev: BlobEvent) => {
      if (ev.data && ev.data.size > 0) chunks.push(ev.data);
    };

    try {
      const AudioCtxCtor =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (AudioCtxCtor && stream) {
        audioCtx = new AudioCtxCtor();
        const source = audioCtx.createMediaStreamSource(stream);
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
        const dataArray = new Uint8Array(analyser.frequencyBinCount);
        const tickLevel = () => {
          if (!isRecording.value) return;
          analyser.getByteTimeDomainData(dataArray);
          let sumSq = 0;
          for (let i = 0; i < dataArray.length; i++) {
            const norm = (dataArray[i] - 128) / 128;
            sumSq += norm * norm;
          }
          const rms = Math.sqrt(sumSq / dataArray.length);
          levelPercent.value = Math.min(100, Math.round(rms * 320));
          rafId = requestAnimationFrame(tickLevel);
        };
        rafId = requestAnimationFrame(tickLevel);
      }
    } catch {
      // Optional visual meter
    }

    isRecording.value = true;
    remainingSeconds.value = maxSeconds;
    const effectiveMime = mediaRecorder.mimeType || mimeType || "audio/webm";

    timerId = setInterval(() => {
      remainingSeconds.value = Math.max(0, remainingSeconds.value - 1);
      if (remainingSeconds.value <= 0) {
        stop();
      }
    }, 1000);

    mediaRecorder.onstop = () => {
      isRecording.value = false;
      clearTimersAndMedia();
      if (chunks.length === 0) {
        error.value = "No audio data captured. Please try again.";
        return;
      }
      const blob = new Blob(chunks, { type: effectiveMime });
      const extension = effectiveMime.includes("ogg")
        ? "ogg"
        : effectiveMime.includes("mp4")
        ? "m4a"
        : "webm";
      const objectUrl = URL.createObjectURL(blob);
      onCompleteCallback?.({ blob, mimeType: effectiveMime, extension, objectUrl });
    };

    mediaRecorder.start(250);
  }

  function stop() {
    if (mediaRecorder && mediaRecorder.state !== "inactive") {
      mediaRecorder.stop();
    } else {
      isRecording.value = false;
      clearTimersAndMedia();
    }
  }

  function resetTimer() {
    remainingSeconds.value = maxSeconds;
  }

  onUnmounted(() => {
    stop();
  });

  return {
    isRecording,
    remainingSeconds,
    levelPercent,
    error,
    start,
    stop,
    resetTimer,
  };
}

export function formatMMSS(totalSeconds: number): string {
  const clamped = Math.max(0, Math.floor(totalSeconds));
  const mm = String(Math.floor(clamped / 60)).padStart(2, "0");
  const ss = String(clamped % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}
