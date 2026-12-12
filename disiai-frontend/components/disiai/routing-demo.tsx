// biome-ignore-all lint/performance/noJsxPropsBind: Demo handlers are intentionally local to each control.
"use client";

import { AnimatePresence, motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Bell,
  Check,
  CheckCircle2,
  ChevronRight,
  Clock3,
  Code2,
  Eye,
  Gauge,
  HelpCircle,
  History,
  Home,
  Loader2,
  Lock,
  Menu,
  MessageCircle,
  Mic,
  MoreHorizontal,
  Paperclip,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  Timer,
  UserRound,
  Users,
  Volume2,
  WandSparkles,
  Wifi,
  X,
} from "lucide-react";
import type { ChangeEvent, KeyboardEvent, MouseEvent } from "react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { cn } from "@/lib/utils";

type ModalityId = "text" | "voice" | "avatar";
type PageId = "home" | "chat" | "history" | "settings";

type ContextOverride = {
  intent?: "technical" | "quick_question" | "interpersonal";
  urgency?: "low" | "medium" | "high";
  situation?: "private" | "public" | "hands_free" | "unknown";
  bandwidth?: "low" | "medium" | "high";
  typing_comfortable?: boolean;
};

type DetectedContext = {
  intent: string;
  urgency: string;
  situation: string;
  bandwidth: string;
  historical_preference: string | null;
  typing_comfortable?: boolean | null;
  signals: string[];
};

type InteractionData = {
  assessed: boolean;
  satisfaction: {
    label: "satisfied" | "neutral" | "dissatisfied";
    score: number;
    source: string;
    reason: string;
    signals: string[];
  };
  dissatisfaction_streak: number;
  threshold: number;
  auto_switch: AutoSwitchData | null;
};

type AutoSwitchData = {
  applied: boolean;
  from_modality: string;
  to_modality: string;
  reason: string;
  threshold: number;
  trigger_streak: number;
  undo_available: boolean;
};

type RecommendationData = {
  message_id: number;
  current_modality: string;
  active_modality?: string;
  detected_context: DetectedContext;
  recommended_modality: string;
  modality_switch_detected: boolean;
  from_modality: string;
  to_modality: string;
  explicit_modality?: string | null;
  reason: string;
  confidence: number;
  scores?: Record<string, number>;
  scenario_scores?: Record<string, Record<string, number>>;
  active_scenarios?: string[];
  escalation_level?: number;
  interaction?: InteractionData;
  auto_switch?: AutoSwitchData | null;
  requires_user_confirmation: boolean;
};

type SwitchRequestData = {
  switch_id: number | null;
  from_modality: string;
  to_modality: string;
  active_modality: string;
  reason: string;
  requires_user_confirmation: boolean;
};

type SwitchConfirmData = {
  decision: string;
  active_modality: string;
  from_modality: string;
  to_modality: string;
  evaluation_id: number;
  switching_latency_ms: number;
};

type HealthData = {
  status?: string;
  llm_provider?: string;
  llm_model?: string;
  ollama_reachable?: boolean;
  database_backend?: string;
  database_ready?: boolean;
};

type NetworkInformation = {
  effectiveType?: string;
  downlink?: number;
  rtt?: number;
  saveData?: boolean;
};

type SpeechRecognitionResultItem = {
  transcript: string;
};

type SpeechRecognitionResultEntry = {
  isFinal: boolean;
  0: SpeechRecognitionResultItem;
  length: number;
};

type SpeechRecognitionResultEventLike = {
  results: ArrayLike<SpeechRecognitionResultEntry>;
};

type SpeechRecognitionErrorEventLike = {
  error: string;
};

type SpeechRecognitionLike = {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onend: (() => void) | null;
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null;
  onresult: ((event: SpeechRecognitionResultEventLike) => void) | null;
  start: () => void;
  stop: () => void;
};

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

type MediaResult = {
  audio_url?: string;
  video_url?: string;
  mock?: boolean;
  fallback?: boolean;
  voice_error?: string;
  note?: string;
};

type ConfirmData = {
  decision: string;
  active_modality: string;
  answer: string;
  media: MediaResult;
  context_summary: string;
  switching_latency_ms: number;
};

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  modality?: ModalityId;
  time: string;
};

type ConversationSummary = {
  conversation_id: string;
  title: string;
  preview: string;
  modality: string;
  created_at: string;
  updated_at: string;
};

type ConversationMessage = {
  id: number;
  role: string;
  modality: string;
  content: string;
  created_at: string;
};

type HistoryItem = {
  id: string;
  title: string;
  preview: string;
  mode: ModalityId;
  day: string;
  time: string;
};

type ModalityMeta = {
  detail: string;
  eyebrow: string;
  icon: LucideIcon;
  label: string;
  tone: ModalityId;
};

const MODALITY_META: Record<ModalityId, ModalityMeta> = {
  avatar: {
    detail: "Untuk percakapan santai dengan respons visual.",
    eyebrow: "Imersif & personal",
    icon: UserRound,
    label: "Avatar",
    tone: "avatar",
  },
  text: {
    detail: "Terbaik untuk tugas, riset, dan hal yang ingin kamu baca ulang.",
    eyebrow: "Terstruktur & fleksibel",
    icon: MessageCircle,
    label: "Text",
    tone: "text",
  },
  voice: {
    detail: "Cocok saat kamu ingin berpikir dengan berbicara.",
    eyebrow: "Cepat & natural",
    icon: Mic,
    label: "Voice",
    tone: "voice",
  },
};

const MODALITIES: ModalityId[] = ["text", "voice", "avatar"];

const EXAMPLES: { label: string; text: string }[] = [
  {
    label: "Ringkas riset",
    text: "Ringkas 3 poin penting dari catatan risetku",
  },
  {
    label: "Debug kode",
    text: "Tolong analisis kode Python ini dan jelaskan error-nya",
  },
  {
    label: "Tanya cepat",
    text: "Jelaskan singkat apa itu routing adaptif multimodal",
  },
  {
    label: "Refleksi",
    text: "Bantu aku refleksi singkat tentang hasil riset hari ini",
  },
];

type PurposeValue = "technical" | "quick_question" | "interpersonal";
type SituationValue = "private" | "public" | "hands_free";
type UrgencyValue = "low" | "medium" | "high";
type BandwidthValue = "low" | "medium" | "high";
type TypingValue = "yes" | "no";

type WizardOption<T extends string> = { label: string; value: T };

type WizardAnswers = {
  purpose: PurposeValue;
  situation: SituationValue;
  urgency: UrgencyValue;
  bandwidth: BandwidthValue;
  typing: TypingValue;
};

// Lima pertanyaan ini sengaja memetakan langsung ke lima variabel konteks
// yang dipakai engine (intent, situation, urgency, bandwidth, typing comfort).
const PURPOSE_OPTIONS: WizardOption<PurposeValue>[] = [
  { label: "Mengerjakan tugas", value: "technical" },
  { label: "Mencari jawaban cepat", value: "quick_question" },
  { label: "Berdiskusi atau mengobrol", value: "interpersonal" },
];

const SITUATION_OPTIONS: WizardOption<SituationValue>[] = [
  { label: "Sendiri di ruang privat", value: "private" },
  { label: "Di tempat umum", value: "public" },
  { label: "Sedang sibuk, tangan tidak bebas", value: "hands_free" },
];

const URGENCY_OPTIONS: WizardOption<UrgencyValue>[] = [
  { label: "Santai, tidak terburu-buru", value: "low" },
  { label: "Cukup mendesak", value: "medium" },
  { label: "Sangat mendesak", value: "high" },
];

const BANDWIDTH_OPTIONS: WizardOption<BandwidthValue>[] = [
  { label: "Lambat atau hemat data", value: "low" },
  { label: "Sedang", value: "medium" },
  { label: "Cepat", value: "high" },
];

const TYPING_OPTIONS: WizardOption<TypingValue>[] = [
  { label: "Ya, nyaman mengetik", value: "yes" },
  { label: "Tidak, lebih baik tanpa mengetik", value: "no" },
];

type WizardQuestion = {
  hint: string;
  key: keyof WizardAnswers;
  legend: string;
  options: WizardOption<string>[];
};

const WIZARD_QUESTIONS: WizardQuestion[] = [
  {
    hint: "Menentukan jenis bantuan yang paling cocok.",
    key: "purpose",
    legend: "Apa yang ingin kamu lakukan?",
    options: PURPOSE_OPTIONS,
  },
  {
    hint: "Menentukan privasi dan kebebasan tanganmu.",
    key: "situation",
    legend: "Bagaimana situasimu sekarang?",
    options: SITUATION_OPTIONS,
  },
  {
    hint: "Menentukan seberapa cepat respons dibutuhkan.",
    key: "urgency",
    legend: "Seberapa mendesak kebutuhanmu?",
    options: URGENCY_OPTIONS,
  },
  {
    hint: "Menentukan modalitas paling ringan untuk koneksimu.",
    key: "bandwidth",
    legend: "Bagaimana koneksi internetmu?",
    options: BANDWIDTH_OPTIONS,
  },
  {
    hint: "Menentukan apakah teks masih nyaman untukmu.",
    key: "typing",
    legend: "Apakah kamu nyaman mengetik?",
    options: TYPING_OPTIONS,
  },
];

const WIZARD_RESULT_STEP = WIZARD_QUESTIONS.length + 1;

const DEFAULT_WIZARD_ANSWERS: WizardAnswers = {
  bandwidth: "medium",
  purpose: "technical",
  situation: "private",
  typing: "yes",
  urgency: "low",
};

function wizardOptionLabel(
  options: WizardOption<string>[],
  value: string
): string {
  return options.find((option) => option.value === value)?.label ?? value;
}

const INTENT_META: Record<string, { icon: LucideIcon; label: string }> = {
  interpersonal: { icon: Users, label: "Interpersonal" },
  quick_question: { icon: HelpCircle, label: "Pertanyaan singkat" },
  technical: { icon: Code2, label: "Teknis / analitis" },
};

const URGENCY_LABEL: Record<string, string> = {
  high: "Urgensi tinggi",
  low: "Urgensi rendah",
  medium: "Urgensi sedang",
};

const SITUATION_META: Record<string, { icon: LucideIcon; label: string }> = {
  hands_free: { icon: Volume2, label: "Hands-free" },
  private: { icon: Lock, label: "Privat" },
  public: { icon: Eye, label: "Ruang publik" },
  unknown: { icon: HelpCircle, label: "Tidak diketahui" },
};

const BANDWIDTH_LABEL: Record<string, string> = {
  high: "Bandwidth tinggi",
  low: "Bandwidth rendah",
  medium: "Bandwidth sedang",
  unknown: "Bandwidth unknown",
};

const HEADLINE: Record<ModalityId, string> = {
  avatar: "Lebih personal & ekspresif",
  text: "Fokus tanpa distraksi",
  voice: "Cepat & hands-free",
};

const WAVEFORM = Array.from({ length: 32 }, (_, index) => ({
  height: 0.24 + ((Math.sin(index * 1.63) + 1) / 2) * 0.7,
  id: `wave-${index}`,
  offset: index % 6,
}));

function modeKey(value: string | undefined): ModalityId {
  if (value === "voice" || value === "avatar") {
    return value;
  }
  return "text";
}

function detectBandwidth(): string {
  if (typeof navigator === "undefined") {
    return "unknown";
  }
  const nav = navigator as Navigator & {
    connection?: NetworkInformation;
    mozConnection?: NetworkInformation;
    webkitConnection?: NetworkInformation;
  };
  const connection =
    nav.connection ?? nav.mozConnection ?? nav.webkitConnection;
  if (!connection) {
    return "unknown";
  }
  if (connection.saveData) {
    return "low";
  }
  const effectiveType = connection.effectiveType?.toLowerCase();
  if (effectiveType === "slow-2g" || effectiveType === "2g") {
    return "low";
  }
  if (effectiveType === "3g") {
    return "medium";
  }
  if (effectiveType === "4g" || effectiveType === "5g") {
    return "high";
  }
  return "unknown";
}

function getSpeechRecognitionConstructor(): SpeechRecognitionConstructor | null {
  if (typeof window === "undefined") {
    return null;
  }
  const speechWindow = window as Window & {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return (
    speechWindow.SpeechRecognition ??
    speechWindow.webkitSpeechRecognition ??
    null
  );
}

function formatSpeechError(code: string): string {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "Izin mikrofon ditolak. Aktifkan izin mikrofon di browser atau ketik transkrip manual.";
    case "no-speech":
      return "Tidak ada suara terdeteksi. Coba bicara lebih dekat ke mikrofon.";
    case "audio-capture":
      return "Mikrofon tidak ditemukan atau sedang dipakai aplikasi lain.";
    case "network":
      return "Pengenalan suara browser gagal terhubung (butuh koneksi internet).";
    case "aborted":
      return "";
    default:
      return "Gagal mengenali suara. Coba lagi atau ketik transkrip manual.";
  }
}

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const response = await fetch(url, {
    body: JSON.stringify(body),
    headers: { "Content-Type": "application/json" },
    method: "POST",
  });
  return parseJsonResponse<T>(response);
}

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url, { cache: "no-store" });
  return parseJsonResponse<T>(response);
}

async function parseJsonResponse<T>(response: Response): Promise<T> {
  const raw = await response.text();
  let data: unknown = null;
  try {
    data = raw ? JSON.parse(raw) : null;
  } catch {
    data = null;
  }
  if (!response.ok) {
    const message =
      data && typeof data === "object" && "error" in data
        ? String((data as { error: unknown }).error)
        : raw.slice(0, 160) || `HTTP ${response.status}`;
    throw new Error(message);
  }
  if (data === null) {
    throw new Error("Respons backend bukan JSON. Coba muat ulang halaman.");
  }
  return data as T;
}

function mediaSrc(url: string | undefined): string | undefined {
  if (!url?.startsWith("/media/")) {
    return url;
  }
  return `/api/disiai/media/${url.slice("/media/".length)}`;
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) {
    return "0:00";
  }
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

function clockNow(): string {
  return new Date().toLocaleTimeString("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function startOfLocalDay(date: Date): number {
  return new Date(
    date.getFullYear(),
    date.getMonth(),
    date.getDate()
  ).getTime();
}

function historyDay(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "Sebelumnya";
  }
  const days = Math.round(
    (startOfLocalDay(new Date()) - startOfLocalDay(date)) / 86_400_000
  );
  if (days <= 0) {
    return "Hari ini";
  }
  if (days === 1) {
    return "Kemarin";
  }
  return date.toLocaleDateString("id-ID", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function historyTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "--.--";
  }
  return date
    .toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" })
    .replace(":", ".");
}

function mapConversation(item: ConversationSummary): HistoryItem {
  return {
    day: historyDay(item.updated_at),
    id: item.conversation_id,
    mode: modeKey(item.modality),
    preview: item.preview,
    time: historyTime(item.updated_at),
    title: item.title,
  };
}

function toChatMessage(message: ConversationMessage): ChatMessage {
  return {
    id: String(message.id),
    modality: modeKey(message.modality),
    role: message.role === "assistant" ? "assistant" : "user",
    text: message.content,
    time: historyTime(message.created_at),
  };
}

function ModePill({ mode }: { mode: string }) {
  const meta = MODALITY_META[modeKey(mode)];
  const Icon = meta.icon;
  return (
    <span className={cn("disiai-mode-pill", meta.tone)}>
      <Icon size={13} strokeWidth={1.9} />
      {meta.label}
    </span>
  );
}

function useAudioPlayback({
  src,
  onStart,
  onPause,
  onSeek,
  onTimeUpdate,
}: {
  src: string;
  onStart?: () => void;
  onPause?: () => void;
  onSeek?: (seconds: number) => void;
  onTimeUpdate?: (seconds: number) => void;
}) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(0);
  const [autoplayBlocked, setAutoplayBlocked] = useState(false);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) {
      return;
    }
    const handlePlay = () => {
      setPlaying(true);
      setAutoplayBlocked(false);
      onStart?.();
    };
    const handlePause = () => {
      setPlaying(false);
      onPause?.();
    };
    const handleTime = () => {
      setProgress(audio.currentTime);
      onTimeUpdate?.(audio.currentTime);
    };
    const handleMeta = () => setDuration(audio.duration || 0);
    const handleEnd = () => {
      setPlaying(false);
      setProgress(0);
      onPause?.();
    };
    audio.addEventListener("play", handlePlay);
    audio.addEventListener("pause", handlePause);
    audio.addEventListener("timeupdate", handleTime);
    audio.addEventListener("loadedmetadata", handleMeta);
    audio.addEventListener("ended", handleEnd);
    return () => {
      audio.removeEventListener("play", handlePlay);
      audio.removeEventListener("pause", handlePause);
      audio.removeEventListener("timeupdate", handleTime);
      audio.removeEventListener("loadedmetadata", handleMeta);
      audio.removeEventListener("ended", handleEnd);
    };
  }, [onPause, onStart, onTimeUpdate]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio || !src) {
      return;
    }
    let cancelled = false;
    setAutoplayBlocked(false);
    setPlaying(false);
    setProgress(0);
    audio.currentTime = 0;

    async function autoPlay() {
      if (!audio) {
        return;
      }
      try {
        await audio.play();
        if (!cancelled) {
          setPlaying(true);
          setAutoplayBlocked(false);
        }
      } catch (cause: unknown) {
        if (cancelled) {
          return;
        }
        if (cause instanceof DOMException && cause.name === "AbortError") {
          return;
        }
        setPlaying(false);
        setAutoplayBlocked(true);
      }
    }

    autoPlay().catch(() => undefined);
    return () => {
      cancelled = true;
      audio.pause();
    };
  }, [src]);

  const toggle = useCallback(async () => {
    const audio = audioRef.current;
    if (!audio) {
      return;
    }
    if (playing) {
      audio.pause();
      setPlaying(false);
      return;
    }
    setAutoplayBlocked(false);
    try {
      await audio.play();
      setPlaying(true);
    } catch {
      setPlaying(false);
      setAutoplayBlocked(true);
    }
  }, [playing]);

  const seek = useCallback(
    (event: ChangeEvent<HTMLInputElement>) => {
      const audio = audioRef.current;
      if (!audio) {
        return;
      }
      const value = Number(event.target.value);
      audio.currentTime = value;
      setProgress(value);
      onSeek?.(value);
    },
    [onSeek]
  );

  return {
    audioRef,
    autoplayBlocked,
    duration,
    playing,
    progress,
    seek,
    toggle,
  };
}

function AudioPlayer({ src, transcript }: { src: string; transcript: string }) {
  const {
    audioRef,
    autoplayBlocked,
    duration,
    playing,
    progress,
    seek,
    toggle,
  } = useAudioPlayback({ src });

  return (
    <div className="disiai-audio-card">
      <div className="disiai-audio-main">
        <button
          aria-label={playing ? "Jeda audio" : "Putar audio"}
          className="disiai-play-btn"
          onClick={() => {
            toggle().catch(() => undefined);
          }}
          type="button"
        >
          {playing ? (
            <Pause size={16} />
          ) : (
            <Play className="disiai-play-icon" size={16} />
          )}
        </button>
        <div className="disiai-audio-body">
          <div className="disiai-wave">
            {WAVEFORM.map((bar) => (
              <motion.span
                animate={{ opacity: playing ? [0.4, 1, 0.4] : 0.55 }}
                key={bar.id}
                style={{ height: `${bar.height * 100}%` }}
                transition={{
                  delay: bar.offset * 0.07,
                  duration: 0.65 + bar.offset * 0.12,
                  repeat: playing ? Number.POSITIVE_INFINITY : 0,
                }}
              />
            ))}
          </div>
          <div className="disiai-audio-time">
            <span>{formatTime(progress)}</span>
            <span>{formatTime(duration)}</span>
          </div>
        </div>
      </div>
      <input
        aria-label="Posisi audio"
        className="disiai-audio-range"
        max={duration || 0}
        min={0}
        onChange={seek}
        step={0.1}
        type="range"
        value={progress}
      />
      {autoplayBlocked ? (
        <p className="disiai-video-note">
          Browser menahan putar otomatis; klik tombol putar untuk mendengar
          suara.
        </p>
      ) : null}
      <audio
        className="disiai-hidden-audio"
        preload="auto"
        ref={audioRef}
        src={src}
      >
        <track
          kind="captions"
          label="Transkrip"
          src={`data:text/vtt,${encodeURIComponent(
            `WEBVTT\n\n00:00:00.000 --> 00:10:00.000\n${transcript.replaceAll("\n", " ")}`
          )}`}
          srcLang="id"
        />
      </audio>
    </div>
  );
}

const ENVELOPE_FPS = 40;

async function extractSpeechEnvelope(
  url: string,
  signal: AbortSignal
): Promise<number[]> {
  const response = await fetch(url, { signal });
  if (!response.ok) {
    return [];
  }
  const buffer = await response.arrayBuffer();
  const BrowserOfflineAudioContext =
    window.OfflineAudioContext ??
    (
      window as Window & {
        webkitOfflineAudioContext?: typeof OfflineAudioContext;
      }
    ).webkitOfflineAudioContext;
  const BrowserAudioContext =
    window.AudioContext ??
    (window as Window & { webkitAudioContext?: typeof AudioContext })
      .webkitAudioContext;

  let decoded: AudioBuffer | null = null;
  if (BrowserOfflineAudioContext) {
    const offline = new BrowserOfflineAudioContext(1, 1, 22_050);
    decoded = await offline.decodeAudioData(buffer.slice(0));
  } else if (BrowserAudioContext) {
    const ctx = new BrowserAudioContext();
    try {
      decoded = await ctx.decodeAudioData(buffer.slice(0));
    } finally {
      await ctx.close().catch(() => undefined);
    }
  }
  if (!decoded || decoded.length === 0) {
    return [];
  }

  const samples = decoded.getChannelData(0);
  const step = Math.max(1, Math.floor(decoded.sampleRate / ENVELOPE_FPS));
  const raw: number[] = [];
  let peak = 0;
  for (let start = 0; start < samples.length; start += step) {
    const end = Math.min(samples.length, start + step);
    let sumSquares = 0;
    for (let index = start; index < end; index += 1) {
      const sample = samples[index] ?? 0;
      sumSquares += sample * sample;
    }
    const rms = Math.sqrt(sumSquares / Math.max(1, end - start));
    if (rms > peak) {
      peak = rms;
    }
    raw.push(rms);
  }
  if (peak <= 0) {
    return raw;
  }
  return raw.map((rms) => Math.min(1, rms / (peak * 0.72)));
}

function AvatarPlayer({
  audioSrc,
  videoSrc,
  transcript,
  mock,
}: {
  audioSrc?: string | null;
  videoSrc?: string | null;
  transcript: string;
  mock?: boolean;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const envelopeRef = useRef<number[]>([]);
  const [mouth, setMouth] = useState(0);
  const useVideo = Boolean(videoSrc && !mock);
  const resolvedAudioSrc = audioSrc ? (mediaSrc(audioSrc) ?? "") : "";

  const handleVideoStart = useCallback(() => {
    videoRef.current?.play().catch(() => undefined);
  }, []);

  const handleVideoPause = useCallback(() => {
    setMouth(0);
    videoRef.current?.pause();
  }, []);

  const handleVideoTime = useCallback((seconds: number) => {
    const video = videoRef.current;
    if (video && Number.isFinite(video.duration) && video.duration > 0) {
      const target = seconds % video.duration;
      if (Math.abs(video.currentTime - target) > 0.35) {
        video.currentTime = target;
      }
    }
  }, []);

  const handleVideoSeek = useCallback((seconds: number) => {
    const video = videoRef.current;
    if (video && Number.isFinite(video.duration) && video.duration > 0) {
      video.currentTime = seconds % video.duration;
    }
  }, []);

  const {
    audioRef,
    autoplayBlocked,
    duration,
    playing,
    progress,
    seek,
    toggle,
  } = useAudioPlayback({
    onPause: handleVideoPause,
    onSeek: handleVideoSeek,
    onStart: handleVideoStart,
    onTimeUpdate: handleVideoTime,
    src: resolvedAudioSrc,
  });

  useEffect(() => {
    envelopeRef.current = [];
    if (!resolvedAudioSrc) {
      return;
    }
    const controller = new AbortController();
    extractSpeechEnvelope(resolvedAudioSrc, controller.signal)
      .then((envelope) => {
        if (!controller.signal.aborted) {
          envelopeRef.current = envelope;
        }
      })
      .catch(() => undefined);
    return () => {
      controller.abort();
    };
  }, [resolvedAudioSrc]);

  useEffect(() => {
    if (!playing) {
      setMouth(0);
      return;
    }
    let frame = 0;
    const tick = () => {
      const audio = audioRef.current;
      if (audio) {
        const envelope = envelopeRef.current;
        if (envelope.length > 0) {
          const bucket = Math.min(
            envelope.length - 1,
            Math.max(0, Math.floor(audio.currentTime * ENVELOPE_FPS))
          );
          setMouth(envelope[bucket] ?? 0);
        } else {
          setMouth(0.25 + Math.abs(Math.sin(audio.currentTime * 14)) * 0.55);
        }
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
    };
  }, [audioRef, playing]);

  return (
    <div className="disiai-avatar-stage disiai-avatar-player">
      <div className="disiai-avatar-visual">
        {useVideo ? (
          <video
            className="disiai-avatar-video"
            loop
            muted
            playsInline
            ref={videoRef}
            src={mediaSrc(videoSrc ?? "") ?? undefined}
          />
        ) : (
          <>
            <span className="disiai-avatar-glow" />
            <span className="disiai-avatar-head" />
            <span
              className="disiai-avatar-mouth"
              style={{ transform: `scaleY(${0.55 + mouth * 1.6})` }}
            />
            <span className="disiai-avatar-body" />
          </>
        )}
        <span className="disiai-speaking-badge">
          <UserRound size={12} /> {playing ? "Avatar berbicara" : "Avatar siap"}
        </span>
      </div>
      <div className="disiai-avatar-copy">
        <h2>Avatar siap menemani</h2>
        <p>
          {useVideo
            ? "Video lip-sync diputar bersamaan dengan suara dari satu tombol."
            : "Suara dan ekspresi avatar digerakkan bersama oleh satu pemutar."}
        </p>
        <div className="disiai-avatar-controls">
          <button
            aria-label={playing ? "Jeda avatar" : "Putar avatar"}
            className="disiai-play-btn"
            onClick={() => {
              toggle().catch(() => undefined);
            }}
            type="button"
          >
            {playing ? (
              <Pause size={16} />
            ) : (
              <Play className="disiai-play-icon" size={16} />
            )}
          </button>
          <div className="disiai-audio-body">
            <div className="disiai-wave">
              {WAVEFORM.map((bar) => (
                <motion.span
                  animate={{ opacity: playing ? [0.4, 1, 0.4] : 0.55 }}
                  key={bar.id}
                  style={{ height: `${bar.height * 100}%` }}
                  transition={{
                    delay: bar.offset * 0.07,
                    duration: 0.65 + bar.offset * 0.12,
                    repeat: playing ? Number.POSITIVE_INFINITY : 0,
                  }}
                />
              ))}
            </div>
            <div className="disiai-audio-time">
              <span>{formatTime(progress)}</span>
              <span>{formatTime(duration)}</span>
            </div>
          </div>
        </div>
        <input
          aria-label="Posisi suara avatar"
          className="disiai-audio-range"
          max={duration || 0}
          min={0}
          onChange={seek}
          step={0.1}
          type="range"
          value={progress}
        />
        {autoplayBlocked ? (
          <p className="disiai-video-note">
            Browser menahan putar otomatis; klik tombol putar untuk mendengar
            suara avatar.
          </p>
        ) : null}
        {resolvedAudioSrc ? (
          <audio
            className="disiai-hidden-audio"
            preload="auto"
            ref={audioRef}
            src={resolvedAudioSrc}
          >
            <track
              kind="captions"
              label="Transkrip"
              src={`data:text/vtt,${encodeURIComponent(
                `WEBVTT\n\n00:00:00.000 --> 00:10:00.000\n${transcript.replaceAll("\n", " ")}`
              )}`}
              srcLang="id"
            />
          </audio>
        ) : null}
      </div>
    </div>
  );
}

export function RoutingDemo() {
  const conversationId = useRef<string | null>(null);
  const chatScrollRef = useRef<HTMLDivElement>(null);
  const [page, setPage] = useState<PageId>("home");
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatTitle, setChatTitle] = useState("Percakapan baru");
  const [historyItems, setHistoryItems] = useState<HistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [inputModality, setInputModality] = useState<ModalityId>("text");
  const [bandwidth, setBandwidth] = useState("unknown");
  const [today, setToday] = useState("Hari ini");
  const [health, setHealth] = useState<HealthData | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [recommendation, setRecommendation] =
    useState<RecommendationData | null>(null);
  const [result, setResult] = useState<ConfirmData | null>(null);
  const [pendingSwitch, setPendingSwitch] =
    useState<SwitchRequestData | null>(null);
  const [switchNotice, setSwitchNotice] = useState<string | null>(null);
  const [undoTarget, setUndoTarget] = useState<{
    from: ModalityId;
    to: ModalityId;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [traceStep, setTraceStep] = useState(0);
  const [mobileNav, setMobileNav] = useState(false);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [wizardStep, setWizardStep] = useState(1);
  const [wizardAnswers, setWizardAnswers] =
    useState<WizardAnswers>(DEFAULT_WIZARD_ANSWERS);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const voicePrefixRef = useRef("");
  const [voiceListening, setVoiceListening] = useState(false);
  const [speechSupported, setSpeechSupported] = useState(true);
  const [speechError, setSpeechError] = useState<string | null>(null);
  const [historyFilter, setHistoryFilter] = useState("Semua");
  const [historyQuery, setHistoryQuery] = useState("");
  const [showContext, setShowContext] = useState(true);
  const [smoothMotion, setSmoothMotion] = useState(true);
  const [settingsTab, setSettingsTab] = useState<
    "preferensi" | "engine" | "tentang"
  >("preferensi");

  useEffect(() => {
    setBandwidth(detectBandwidth());
    setSpeechSupported(Boolean(getSpeechRecognitionConstructor()));
    setToday(
      new Date().toLocaleDateString("id-ID", {
        day: "numeric",
        month: "short",
        weekday: "long",
        year: "numeric",
      })
    );
    let cancelled = false;
    fetch("/api/disiai/health", { cache: "no-store" })
      .then((response) => {
        if (!response.ok) {
          throw new Error("offline");
        }
        return response.json() as Promise<HealthData>;
      })
      .then((data) => {
        if (!cancelled) {
          setHealth(data);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setHealthError(true);
        }
      });
    return () => {
      cancelled = true;
      const recognition = recognitionRef.current;
      recognitionRef.current = null;
      if (recognition) {
        recognition.onend = null;
        recognition.onerror = null;
        recognition.onresult = null;
        try {
          recognition.stop();
        } catch {
          // Ignore errors if recognition already ended.
        }
      }
    };
  }, []);

  useEffect(() => {
    if (!busy || recommendation) {
      return;
    }
    setTraceStep(1);
    const timers = [1, 2, 3].map((step) =>
      window.setTimeout(() => setTraceStep(step + 1), step * 480)
    );
    return () => {
      for (const timer of timers) {
        window.clearTimeout(timer);
      }
    };
  }, [busy, recommendation]);

  // Tanpa ini kartu rekomendasi/konfirmasi baru muncul di bawah area pandang,
  // sehingga tombol persetujuan tertutup dock input dan pengguna mengira
  // perpindahan modalitas tidak terjadi. Scroll instan dipakai supaya tombol
  // langsung dapat diklik (animasi smooth bisa berhenti di tengah di beberapa
  // browser dan meninggalkan tombol di balik dock).
  useEffect(() => {
    if (page !== "chat") {
      return;
    }
    const node = chatScrollRef.current;
    if (!node) {
      return;
    }
    const toBottom = () => {
      node.scrollTop = node.scrollHeight;
    };
    toBottom();
    const frame = window.requestAnimationFrame(toBottom);
    return () => window.cancelAnimationFrame(frame);
  }, [
    page,
    messages,
    recommendation,
    pendingSwitch,
    result,
    error,
    busy,
  ]);

  const getConversationId = useCallback(() => {
    if (!conversationId.current) {
      conversationId.current = `disiai-${crypto.randomUUID()}`;
    }
    return conversationId.current;
  }, []);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const data = await getJson<{ conversations: ConversationSummary[] }>(
        "/api/disiai/conversations"
      );
      setHistoryItems(data.conversations.map(mapConversation));
    } catch {
      // Biarkan daftar lama tetap tampil; status backend ada di topbar.
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    if (page === "home" || page === "history") {
      loadHistory().catch(() => undefined);
    }
  }, [loadHistory, page]);

  const stopVoiceInput = useCallback(() => {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    if (recognition) {
      recognition.onend = null;
      recognition.onerror = null;
      recognition.onresult = null;
      try {
        recognition.stop();
      } catch {
        // Ignore errors if recognition already ended.
      }
    }
    setVoiceListening(false);
  }, []);

  const toggleVoiceInput = useCallback(() => {
    if (voiceListening) {
      stopVoiceInput();
      return;
    }
    const Recognition = getSpeechRecognitionConstructor();
    if (!Recognition) {
      setSpeechSupported(false);
      setSpeechError(
        "Browser ini belum mendukung Web Speech API. Gunakan Chrome atau Edge, atau ketik transkrip manual."
      );
      return;
    }

    setSpeechError(null);
    voicePrefixRef.current = draft.trim();
    const recognition = new Recognition();
    recognition.lang = "id-ID";
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onresult = (event) => {
      const parts: string[] = [];
      for (const entry of Array.from(event.results)) {
        const transcript = entry?.[0]?.transcript?.trim();
        if (transcript) {
          parts.push(transcript);
        }
      }
      const spoken = parts.join(" ").trim();
      const prefix = voicePrefixRef.current;
      if (spoken) {
        setDraft(prefix ? `${prefix} ${spoken}` : spoken);
      }
    };

    recognition.onerror = (event) => {
      const message = formatSpeechError(event.error);
      if (message) {
        setSpeechError(message);
      }
      recognitionRef.current = null;
      setVoiceListening(false);
    };

    recognition.onend = () => {
      recognitionRef.current = null;
      setVoiceListening(false);
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
      setVoiceListening(true);
    } catch {
      recognitionRef.current = null;
      setVoiceListening(false);
      setSpeechError(
        "Tidak dapat memulai mikrofon. Pastikan tidak ada tab lain yang mengunci mikrofon."
      );
    }
  }, [draft, stopVoiceInput, voiceListening]);

  const applyConfirm = useCallback((data: ConfirmData) => {
    setResult(data);
    setInputModality(modeKey(data.active_modality));
    setSwitchNotice(null);
    setMessages((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        modality: modeKey(data.active_modality),
        role: "assistant",
        text: data.answer,
        time: clockNow(),
      },
    ]);
  }, []);

  const analyze = useCallback(
    async (
      override?: {
        modality?: ModalityId;
        text?: string;
        context?: ContextOverride;
        forceRecommendation?: boolean;
      }
    ) => {
      stopVoiceInput();
      setSpeechError(null);
      const payloadText = (override?.text ?? draft).trim();
      if (!payloadText || busy) {
        return;
      }
      // HITL tetap terjaga: rekomendasi lama tidak pernah dieksekusi tanpa
      // konfirmasi, jadi aman dibatalkan saat pesan baru dikirim.
      if (recommendation && !result) {
        setRecommendation(null);
        setResult(null);
      }
      // Permintaan switch yang belum dikonfirmasi juga tidak dieksekusi.
      setPendingSwitch(null);
      setSwitchNotice(null);
      const payloadModality = override?.modality ?? inputModality;
      setChatTitle((current) =>
        current === "Percakapan baru" ? payloadText.slice(0, 70) : current
      );
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          modality: payloadModality,
          role: "user",
          text: payloadText,
          time: clockNow(),
        },
      ]);
      setBusy(true);
      setError(null);
      setResult(null);
      setRecommendation(null);
      setTraceStep(0);
      try {
        const data = await postJson<RecommendationData>(
          "/api/disiai/recommend",
          {
            bandwidth,
            conversation_id: getConversationId(),
            input_modality: payloadModality,
            text: payloadText,
            ...(override?.context ?? {}),
          }
        );
        const autoSwitch = data.auto_switch?.applied ? data.auto_switch : null;
        const autoTarget = autoSwitch
          ? modeKey(autoSwitch.to_modality)
          : payloadModality;
        if (autoSwitch) {
          // Inisiatif sistem: setelah ambang ketidakpuasan, modalitas naik satu
          // tingkat tanpa kartu HITL. Pengguna tetap bisa mengurungkannya.
          setInputModality(autoTarget);
          setUndoTarget({
            from: modeKey(autoSwitch.from_modality),
            to: autoTarget,
          });
          setSwitchNotice(
            `Sistem mendeteksi ${autoSwitch.trigger_streak} respons tidak memuaskan. ` +
              `Mode otomatis naik ke ${MODALITY_META[autoTarget].label}.`
          );
        } else {
          setUndoTarget(null);
        }

        const explicitSwitch =
          data.explicit_modality &&
          modeKey(data.explicit_modality) !== payloadModality;
        if (!autoSwitch && (override?.forceRecommendation || explicitSwitch)) {
          // Rekomendasi/HITL hanya muncul saat wizard atau permintaan pindah
          // modalitas eksplisit dari user.
          setRecommendation(data);
        } else {
          // Modalitas sudah dipilih: lanjut chat di jalur yang sama (atau jalur
          // hasil eskalasi otomatis) tanpa menawarkan perpindahan lagi.
          const confirmed = await postJson<ConfirmData>("/api/disiai/confirm", {
            conversation_id: getConversationId(),
            decision: "accept",
            message_id: data.message_id,
            target_modality: autoTarget,
          });
          applyConfirm(confirmed);
          if (autoSwitch) {
            // applyConfirm membersihkan notice; tampilkan lagi setelah jawaban
            // modalitas baru diterima.
            setSwitchNotice(
              `Sistem mendeteksi ${autoSwitch.trigger_streak} respons tidak memuaskan. ` +
                `Mode otomatis naik ke ${MODALITY_META[autoTarget].label}.`
            );
          }
        }
        setTraceStep(4);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Analisis gagal");
      } finally {
        setBusy(false);
      }
    },
    [
      applyConfirm,
      bandwidth,
      busy,
      draft,
      getConversationId,
      inputModality,
      recommendation,
      result,
      stopVoiceInput,
    ]
  );

  const decide = useCallback(
    async (decision: "accept" | "reject") => {
      if (!recommendation || busy) {
        return;
      }
      setBusy(true);
      setError(null);
      try {
        const data = await postJson<ConfirmData>("/api/disiai/confirm", {
          conversation_id: getConversationId(),
          decision,
          message_id: recommendation.message_id,
        });
        // Setelah HITL disetujui, dock langsung mengikuti modalitas aktif.
        applyConfirm(data);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Konfirmasi gagal");
      } finally {
        setBusy(false);
      }
    },
    [applyConfirm, busy, getConversationId, recommendation]
  );

  const resetChat = useCallback(() => {
    stopVoiceInput();
    setDraft("");
    setMessages([]);
    setChatTitle("Percakapan baru");
    setRecommendation(null);
    setResult(null);
    setPendingSwitch(null);
    setSwitchNotice(null);
    setUndoTarget(null);
    setSpeechError(null);
    setError(null);
    setTraceStep(0);
    conversationId.current = null;
  }, [stopVoiceInput]);

  const openConversation = useCallback(
    async (item: HistoryItem) => {
      if (busy) {
        return;
      }
      resetChat();
      conversationId.current = item.id;
      setChatTitle(item.title);
      setInputModality(item.mode);
      setPage("chat");
      setMobileNav(false);
      setBusy(true);
      try {
        const data = await getJson<{ messages: ConversationMessage[] }>(
          `/api/disiai/conversations/${encodeURIComponent(item.id)}/messages`
        );
        setMessages(data.messages.map(toChatMessage));
      } catch (cause) {
        setError(
          cause instanceof Error ? cause.message : "Gagal memuat percakapan"
        );
      } finally {
        setBusy(false);
      }
    },
    [busy, resetChat]
  );

  const startChat = useCallback(
    (modality: ModalityId, prompt = "") => {
      resetChat();
      setInputModality(modality);
      setPage("chat");
      setMobileNav(false);
      setWizardOpen(false);
      if (prompt.trim()) {
        setDraft(prompt);
        analyze({ modality, text: prompt });
      }
    },
    [analyze, resetChat]
  );

  const applyExample = useCallback((example: string) => {
    setDraft(example);
    setRecommendation(null);
    setResult(null);
    setError(null);
    setTraceStep(0);
  }, []);

  const changeModality = useCallback(
    async (modality: ModalityId) => {
      if (modality === inputModality || busy) {
        return;
      }
      // Rekomendasi yang belum diputuskan dibatalkan, bukan dieksekusi.
      setRecommendation(null);
      setError(null);
      setSwitchNotice(null);
      setUndoTarget(null);
      setTraceStep(0);
      stopVoiceInput();
      setSpeechError(null);
      setBusy(true);
      try {
        const data = await postJson<SwitchRequestData>(
          "/api/disiai/switch/request",
          {
            conversation_id: getConversationId(),
            from_modality: inputModality,
            source: "button",
            to_modality: modality,
          }
        );
        if (data.requires_user_confirmation && data.switch_id) {
          setPendingSwitch(data);
          setTraceStep(4);
        } else {
          setPendingSwitch(null);
          setInputModality(modeKey(data.active_modality));
        }
      } catch (cause) {
        setError(
          cause instanceof Error ? cause.message : "Permintaan switch gagal"
        );
      } finally {
        setBusy(false);
      }
    },
    [busy, getConversationId, inputModality, stopVoiceInput]
  );

  const decideSwitch = useCallback(
    async (decision: "accept" | "reject") => {
      if (!pendingSwitch?.switch_id || busy) {
        return;
      }
      setBusy(true);
      setError(null);
      try {
        const data = await postJson<SwitchConfirmData>(
          "/api/disiai/switch/confirm",
          {
            conversation_id: getConversationId(),
            decision,
            switch_id: pendingSwitch.switch_id,
          }
        );
        const finalMode = modeKey(data.active_modality);
        setInputModality(finalMode);
        setPendingSwitch(null);
        setUndoTarget(null);
        setTraceStep(0);
        setSwitchNotice(
          decision === "accept"
            ? `Mode aktif: ${MODALITY_META[finalMode].label}. Perpindahan tercatat di evaluation_log (${data.switching_latency_ms} ms).`
            : `Perpindahan dibatalkan. Tetap di ${MODALITY_META[finalMode].label}.`
        );
      } catch (cause) {
        setError(
          cause instanceof Error ? cause.message : "Konfirmasi switch gagal"
        );
      } finally {
        setBusy(false);
      }
    },
    [busy, getConversationId, pendingSwitch]
  );

  const undoAutoSwitch = useCallback(async () => {
    if (!undoTarget || busy) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await postJson<{ active_modality: string; message: string }>(
        "/api/disiai/interaction/undo",
        {
          conversation_id: getConversationId(),
          to_modality: undoTarget.from,
        }
      );
      setInputModality(undoTarget.from);
      setSwitchNotice(
        `Eskalasi otomatis dibatalkan. Mode kembali ke ${MODALITY_META[undoTarget.from].label}.`
      );
      setUndoTarget(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Gagal mengurungkan");
    } finally {
      setBusy(false);
    }
  }, [busy, getConversationId, undoTarget]);

  const handleExampleClick = useCallback(
    (event: MouseEvent<HTMLButtonElement>) => {
      const { example } = event.currentTarget.dataset;
      if (example) {
        applyExample(example);
      }
    },
    [applyExample]
  );

  const handleDraftChange = useCallback(
    (event: ChangeEvent<HTMLTextAreaElement>) => {
      setDraft(event.target.value);
    },
    []
  );

  const handleDraftKeyDown = useCallback(
    (event: KeyboardEvent<HTMLTextAreaElement>) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        analyze();
      }
    },
    [analyze]
  );

  const openWizard = useCallback(() => {
    setWizardStep(1);
    setRecommendation(null);
    setResult(null);
    setError(null);
    setWizardOpen(true);
  }, []);

  const updateWizardAnswer = useCallback(
    (key: keyof WizardAnswers, value: string) => {
      setWizardAnswers((current) => ({ ...current, [key]: value }));
    },
    []
  );

  const wizardText = useMemo(() => {
    const purposeLabel = wizardOptionLabel(
      PURPOSE_OPTIONS,
      wizardAnswers.purpose
    );
    const situationLabel = wizardOptionLabel(
      SITUATION_OPTIONS,
      wizardAnswers.situation
    );
    const urgencyLabel = wizardOptionLabel(
      URGENCY_OPTIONS,
      wizardAnswers.urgency
    );
    const bandwidthLabel = wizardOptionLabel(
      BANDWIDTH_OPTIONS,
      wizardAnswers.bandwidth
    );
    const typingLabel = wizardOptionLabel(TYPING_OPTIONS, wizardAnswers.typing);
    return `${purposeLabel}. ${situationLabel}. ${urgencyLabel}. Koneksi ${bandwidthLabel.toLowerCase()}. ${typingLabel}.`;
  }, [wizardAnswers]);

  const runWizard = useCallback(async () => {
    setWizardStep(WIZARD_RESULT_STEP);
    setError(null);
    setResult(null);
    setRecommendation(null);
    setBusy(true);
    try {
      const data = await postJson<RecommendationData>(
        "/api/disiai/recommend",
        {
          bandwidth: wizardAnswers.bandwidth,
          conversation_id: getConversationId(),
          input_modality: "text",
          intent: wizardAnswers.purpose,
          situation: wizardAnswers.situation,
          text: wizardText,
          typing_comfortable: wizardAnswers.typing === "yes",
          urgency: wizardAnswers.urgency,
        }
      );
      setRecommendation(data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Analisis gagal");
    } finally {
      setBusy(false);
    }
  }, [getConversationId, wizardAnswers, wizardText]);

  const finishWizard = useCallback(() => {
    const modality = modeKey(recommendation?.recommended_modality ?? "text");
    setInputModality(modality);
    setDraft(wizardText);
    // Wizard hanya memilih modalitas awal. Bawa state bersih ke chat agar
    // tidak ada kartu persetujuan lama yang muncul lagi.
    setRecommendation(null);
    setResult(null);
    setPendingSwitch(null);
    setSwitchNotice(null);
    setTraceStep(0);
    setWizardOpen(false);
    setPage("chat");
    setMobileNav(false);
  }, [recommendation, wizardText]);

  const recommendationMeta = recommendation
    ? MODALITY_META[modeKey(recommendation.recommended_modality)]
    : null;
  const RecommendationIcon = recommendationMeta?.icon;
  const pendingSwitchMeta = pendingSwitch
    ? MODALITY_META[modeKey(pendingSwitch.to_modality)]
    : null;
  const PendingSwitchIcon = pendingSwitchMeta?.icon;
  const pendingSwitchFromMeta = pendingSwitch
    ? MODALITY_META[modeKey(pendingSwitch.from_modality)]
    : null;
  const reason = recommendation
    ? (recommendation.reason.split("Skor:")[0] ?? recommendation.reason).trim()
    : "";
  const confidence = recommendation
    ? Math.round(recommendation.confidence * 100)
    : 0;
  const scoreEntries = Object.entries(recommendation?.scores ?? {}).sort(
    (a, b) => b[1] - a[1]
  );
  const maxScore = Math.max(
    ...Object.values(recommendation?.scores ?? { text: 0.01 }),
    0.01
  );
  const intentMeta = recommendation
    ? (INTENT_META[recommendation.detected_context.intent] ?? {
        icon: Sparkles,
        label: recommendation.detected_context.intent,
      })
    : null;
  const situationMeta = recommendation
    ? (SITUATION_META[recommendation.detected_context.situation] ?? {
        icon: Sparkles,
        label: recommendation.detected_context.situation,
      })
    : null;
  const IntentIcon = intentMeta?.icon;
  const SituationIcon = situationMeta?.icon;
  const pendingDecision = Boolean(recommendation && !result);
  const wizardQuestion =
    wizardStep <= WIZARD_QUESTIONS.length
      ? WIZARD_QUESTIONS[wizardStep - 1]
      : null;
  const wizardProgress =
    wizardStep >= WIZARD_RESULT_STEP
      ? 100
      : Math.round((wizardStep / WIZARD_RESULT_STEP) * 100);
  const wizardPurposeLabel = wizardOptionLabel(
    PURPOSE_OPTIONS,
    wizardAnswers.purpose
  );
  const wizardSituationLabel = wizardOptionLabel(
    SITUATION_OPTIONS,
    wizardAnswers.situation
  );
  const wizardUrgencyLabel = wizardOptionLabel(
    URGENCY_OPTIONS,
    wizardAnswers.urgency
  );
  const wizardBandwidthLabel = wizardOptionLabel(
    BANDWIDTH_OPTIONS,
    wizardAnswers.bandwidth
  );
  const wizardTypingLabel = wizardOptionLabel(
    TYPING_OPTIONS,
    wizardAnswers.typing
  );
  const activeModeKey = modeKey(
    result?.active_modality ?? recommendation?.to_modality ?? inputModality
  );
  const activeMeta = MODALITY_META[activeModeKey];
  const filteredHistory = historyItems.filter((item) => {
    const matchesMode =
      historyFilter === "Semua" ||
      item.mode === historyFilter.toLowerCase();
    const query = historyQuery.trim().toLowerCase();
    const matchesQuery =
      !query ||
      item.title.toLowerCase().includes(query) ||
      item.preview.toLowerCase().includes(query);
    return matchesMode && matchesQuery;
  });
  const historyDays = Array.from(
    new Set(filteredHistory.map((item) => item.day))
  );

  const statusLabel = healthError
    ? "Backend offline"
    : health
      ? (health.llm_model ?? health.llm_provider ?? "Engine siap")
      : "Menghubungkan";

  return (
    <div
      className={cn("disiai-app", !smoothMotion && "disiai-no-motion")}
      data-testid="disiai-app"
    >
      {mobileNav ? (
        <button
          aria-label="Tutup menu"
          className="disiai-nav-scrim"
          onClick={() => setMobileNav(false)}
          type="button"
        />
      ) : null}

      <aside className={cn("disiai-sidebar", mobileNav && "open")}>
        <div className="disiai-sidebar-top">
          <div className="disiai-logo">
            <span className="disiai-logo-mark">
              <Sparkles size={17} />
            </span>
            <span className="disiai-brand">
              DISIAI
              <small>Adaptive Interface</small>
            </span>
            <span className="disiai-beta">BETA</span>
          </div>
          <button
            aria-label="Tutup menu"
            className="disiai-icon-btn disiai-close-nav"
            onClick={() => setMobileNav(false)}
            type="button"
          >
            <X size={19} />
          </button>
        </div>

        <button
          className="disiai-new-chat"
          onClick={() => {
            resetChat();
            setPage("home");
            setMobileNav(false);
          }}
          type="button"
        >
          <span className="disiai-plus-box">
            <Plus size={17} />
          </span>
          <span>
            <strong>Percakapan baru</strong>
            <small>Mulai dari awal</small>
          </span>
        </button>

        <nav className="disiai-nav">
          <button
            className={page === "home" ? "active" : ""}
            onClick={() => {
              setPage("home");
              setMobileNav(false);
            }}
            type="button"
          >
            <Home size={19} />
            Beranda
          </button>
          <button
            className={page === "history" ? "active" : ""}
            onClick={() => {
              setPage("history");
              setMobileNav(false);
            }}
            type="button"
          >
            <History size={19} />
            Riwayat
          </button>
          <button
            className={page === "settings" ? "active" : ""}
            onClick={() => {
              setPage("settings");
              setMobileNav(false);
            }}
            type="button"
          >
            <Settings size={19} />
            Pengaturan
          </button>
        </nav>

        <div className="disiai-sidebar-bottom">
          <span className="disiai-profile-avatar">JS</span>
          <span className="disiai-profile-copy">
            <strong>Joce</strong>
            <small>Prototype workspace</small>
          </span>
          <MoreHorizontal size={17} />
        </div>
      </aside>

      <main className="disiai-main">
        <header className="disiai-topbar">
          <div className="disiai-topbar-left">
            <button
              aria-label="Buka menu"
              className="disiai-icon-btn disiai-menu-btn"
              onClick={() => setMobileNav(true)}
              type="button"
            >
              <Menu size={20} />
            </button>
            <span className="disiai-mobile-logo">
              <Sparkles size={16} /> DISIAI
            </span>
          </div>
          <div className="disiai-topbar-actions">
            <span className="disiai-status-chip">
              <span
                className={cn(
                  "disiai-status-dot",
                  healthError && "disiai-status-dot.offline"
                )}
              />
              {statusLabel}
            </span>
            <button
              aria-label="Notifikasi"
              className="disiai-icon-btn"
              type="button"
            >
              <Bell size={18} />
            </button>
            <button
              aria-label="Buka pengaturan"
              className="disiai-icon-btn"
              onClick={() => setPage("settings")}
              type="button"
            >
              <Settings size={18} />
            </button>
          </div>
        </header>

        {page === "home" ? (
          <div className="disiai-page">
            <section className="disiai-welcome">
              <div>
                <span className="disiai-kicker">
                  <WandSparkles size={15} /> Ruang berpikirmu
                </span>
                <h1>Selamat sore, Joce.</h1>
                <p>Apa yang ingin kamu selesaikan hari ini?</p>
              </div>
              <div className="disiai-date-card">
                <Clock3 size={18} />
                <span>
                  <small>Hari ini</small>
                  {today}
                </span>
              </div>
            </section>

            <section className="disiai-composer">
              <div className="disiai-composer-head">
                <span className="disiai-orb">
                  <Sparkles size={19} />
                </span>
                <span>
                  <strong>Mulai bersama DISIAI</strong>
                  <span>
                    Tulis apa pun, atau biarkan engine memilih modalitasnya.
                  </span>
                </span>
              </div>
              <textarea
                onChange={handleDraftChange}
                onKeyDown={handleDraftKeyDown}
                placeholder="Ceritakan apa yang sedang kamu pikirkan..."
                value={draft}
              />
              <div className="disiai-composer-footer">
                <div className="disiai-quick-tools">
                  <button onClick={openWizard} type="button">
                    <Sparkles size={17} /> Bantu pilih mode
                  </button>
                  <button
                    onClick={() => applyExample(EXAMPLES[0].text)}
                    type="button"
                  >
                    <Paperclip size={17} /> Contoh cepat
                  </button>
                </div>
                <button
                  aria-label="Analisis teks"
                  className="disiai-send-btn"
                  disabled={!draft.trim()}
                  onClick={() => startChat("text", draft)}
                  type="button"
                >
                  <ArrowRight size={20} />
                </button>
              </div>
            </section>

            <div className="disiai-example-row">
              {EXAMPLES.map((example) => (
                <button
                  data-example={example.text}
                  key={example.label}
                  onClick={handleExampleClick}
                  type="button"
                >
                  {example.label}
                </button>
              ))}
            </div>

            <div className="disiai-section-row">
              <div>
                <h2>Pilih cara berinteraksi</h2>
                <p>Kamu bisa berganti mode kapan saja.</p>
              </div>
              <button
                className="disiai-text-btn"
                onClick={openWizard}
                type="button"
              >
                Dapatkan rekomendasi <ChevronRight size={16} />
              </button>
            </div>

            <section className="disiai-mode-grid">
              {MODALITIES.map((modality) => {
                const meta = MODALITY_META[modality];
                const Icon = meta.icon;
                return (
                  <button
                    className="disiai-mode-card"
                    key={modality}
                    onClick={() => startChat(modality, draft)}
                    type="button"
                  >
                    <span className={cn("disiai-mode-icon", meta.tone)}>
                      <Icon size={23} strokeWidth={1.8} />
                    </span>
                    <span className="disiai-mode-number">
                      0{MODALITIES.indexOf(modality) + 1}
                    </span>
                    <strong>{meta.label}</strong>
                    <small>{meta.eyebrow}</small>
                    <p>{meta.detail}</p>
                    <span className="disiai-mode-cta">
                      Mulai {meta.label.toLowerCase()} <ArrowRight size={16} />
                    </span>
                  </button>
                );
              })}
            </section>

            <div className="disiai-section-row disiai-recent-heading">
              <div>
                <h2>Lanjutkan percakapan</h2>
                <p>Kembali ke hal yang belum selesai.</p>
              </div>
              <button
                className="disiai-text-btn"
                onClick={() => setPage("history")}
                type="button"
              >
                Lihat semua <ChevronRight size={16} />
              </button>
            </div>

            <section className="disiai-recent-list">
              {historyItems.length === 0 ? (
                <p className="disiai-empty-note">
                  {historyLoading
                    ? "Memuat riwayat percakapan..."
                    : "Belum ada percakapan tersimpan. Mulai chat pertamamu."}
                </p>
              ) : (
                historyItems.slice(0, 3).map((item) => {
                  const Icon = MODALITY_META[item.mode].icon;
                  return (
                    <button
                      className="disiai-recent-row"
                      key={item.id}
                      onClick={() => openConversation(item)}
                      type="button"
                    >
                      <span className="disiai-recent-icon">
                        <Icon size={18} />
                      </span>
                      <span className="disiai-recent-copy">
                        <strong>{item.title}</strong>
                        <small>{item.preview}</small>
                      </span>
                      <ModePill mode={item.mode} />
                      <span className="disiai-recent-time">{item.time}</span>
                      <ChevronRight size={18} />
                    </button>
                  );
                })
              )}
            </section>
          </div>
        ) : null}

        {page === "chat" ? (
          <div className="disiai-chat-page">
            <header className="disiai-chat-header">
              <button
                aria-label="Kembali ke beranda"
                className="disiai-icon-btn"
                onClick={() => setPage("home")}
                type="button"
              >
                <ArrowLeft size={19} />
              </button>
              <span className="disiai-chat-title">
                <strong>{chatTitle}</strong>
                <span className={busy ? "busy" : ""}>
                  {busy ? "Engine sedang bekerja" : "Engine siap"}
                </span>
              </span>
              <ModePill mode={inputModality} />
              <button
                aria-label="Reset percakapan"
                className="disiai-icon-btn"
                onClick={resetChat}
                type="button"
              >
                <RotateCcw size={17} />
              </button>
            </header>

            <div className="disiai-conversation" ref={chatScrollRef}>
              <div className="disiai-day-divider">
                <span>Hari ini</span>
              </div>

              {inputModality === "voice" && !result ? (
                <section className="disiai-voice-stage">
                  <button
                    aria-label={
                      voiceListening
                        ? "Hentikan input suara"
                        : "Mulai bicara lewat mikrofon"
                    }
                    aria-pressed={voiceListening}
                    className={cn(
                      "disiai-voice-button",
                      voiceListening && "listening"
                    )}
                    disabled={busy}
                    onClick={toggleVoiceInput}
                    type="button"
                  >
                    {voiceListening ? <Pause size={24} /> : <Mic size={24} />}
                    <small>
                      {voiceListening ? "Hentikan" : "Tekan bicara"}
                    </small>
                    {voiceListening ? (
                      <span className="disiai-voice-ring" />
                    ) : null}
                  </button>
                  <h2>
                    {voiceListening ? "Mendengarkan..." : "Siap berbicara?"}
                  </h2>
                  <p>
                    {voiceListening
                      ? "Bicara sekarang, suara langsung diubah ke teks di kotak input. Tekan lagi untuk berhenti."
                      : speechSupported
                        ? "Tekan tombol mikrofon untuk bicara (Bahasa Indonesia), atau ketik transkrip di bawah."
                        : "Browser ini belum mendukung Web Speech API. Gunakan Chrome/Edge atau ketik transkrip di bawah."}
                  </p>
                </section>
              ) : null}

              {messages.length === 0 && inputModality !== "voice" ? (
                <div className="disiai-empty-chat">
                  <span className="disiai-orb">
                    <Sparkles size={20} />
                  </span>
                  <h2>Mulai percakapan</h2>
                  <p>
                    Tulis pesan pertama atau pilih contoh untuk melihat engine
                    bekerja.
                  </p>
                  <button
                    onClick={() => applyExample(EXAMPLES[0].text)}
                    type="button"
                  >
                    Pakai contoh: ringkas riset
                  </button>
                </div>
              ) : null}

              {messages.map((message) => {
                const Icon = message.modality
                  ? MODALITY_META[message.modality].icon
                  : Sparkles;
                return (
                  <div
                    className={cn(
                      "disiai-msg-row",
                      message.role === "user" && "user"
                    )}
                    key={message.id}
                  >
                    {message.role === "assistant" ? (
                      <span className="disiai-msg-avatar">
                        <Icon size={15} />
                      </span>
                    ) : null}
                    <div className="disiai-msg">
                      <p>{message.text}</p>
                      <small>
                        {message.modality
                          ? `${MODALITY_META[message.modality].label} | `
                          : ""}
                        {message.time}
                      </small>
                    </div>
                  </div>
                );
              })}

              {busy && !recommendation ? (
                <div className="disiai-thinking">
                  <Loader2 className="disiai-spin" size={18} />
                  <div>
                    <strong>Engine membaca konteks</strong>
                    <div className="disiai-pipeline-mini">
                      {["EXTRACT", "RULES", "SCORE", "HITL"].map(
                        (label, index) => (
                          <span
                            className={cn(
                              index + 1 <= traceStep && "active",
                              index + 1 < traceStep && "done"
                            )}
                            key={label}
                          >
                            {label}
                          </span>
                        )
                      )}
                    </div>
                  </div>
                </div>
              ) : null}

              {error ? (
                <div className="disiai-error">
                  <AlertCircle size={17} />
                  <span>{error}</span>
                </div>
              ) : null}

              {pendingSwitch && pendingSwitchMeta && PendingSwitchIcon ? (
                <div className="disiai-recommendation disiai-switch-card">
                  <div className="disiai-result-hero">
                    <span
                      className={cn(
                        "disiai-mode-icon",
                        pendingSwitchMeta.tone
                      )}
                    >
                      <PendingSwitchIcon size={26} />
                    </span>
                    <div>
                      <div className="disiai-switch-route">
                        <ModePill mode={pendingSwitch.from_modality} />
                        <ArrowRight size={15} />
                        <ModePill mode={pendingSwitch.to_modality} />
                      </div>
                      <h3>Pindah ke {pendingSwitchMeta.label}?</h3>
                      <p>{pendingSwitch.reason}</p>
                    </div>
                  </div>

                  <div className="disiai-rec-meta">
                    <span>
                      <ShieldCheck size={15} /> Butuh persetujuan
                    </span>
                    <span>
                      <MessageCircle size={15} />{" "}
                      {pendingSwitchFromMeta?.label ?? "Mode saat ini"} →{" "}
                      {pendingSwitchMeta.label}
                    </span>
                  </div>

                  <div className="disiai-rec-actions">
                    <button
                      className="disiai-secondary-btn"
                      disabled={busy}
                      onClick={() => decideSwitch("reject")}
                      type="button"
                    >
                      Batal, tetap di{" "}
                      {pendingSwitchFromMeta?.label ?? "mode ini"}
                    </button>
                    <button
                      className="disiai-primary-btn"
                      disabled={busy}
                      onClick={() => decideSwitch("accept")}
                      type="button"
                    >
                      Setuju & pindah ke {pendingSwitchMeta.label}
                      <ArrowRight size={16} />
                    </button>
                  </div>

                  <p className="disiai-result-note">
                    Mode baru aktif setelah kamu menyetujui. Keputusan dan
                    latensi dicatat di evaluation_log.
                  </p>
                </div>
              ) : null}

              {recommendation && recommendationMeta && RecommendationIcon ? (
                <div className="disiai-recommendation">
                  <div className="disiai-result-hero">
                    <span
                      className={cn(
                        "disiai-mode-icon",
                        recommendationMeta.tone
                      )}
                    >
                      <RecommendationIcon size={26} />
                    </span>
                    <div>
                      <ModePill mode={recommendation.recommended_modality} />
                      <h3>
                        {HEADLINE[modeKey(recommendation.recommended_modality)]}
                      </h3>
                      <p>{reason || recommendation.reason}</p>
                    </div>
                  </div>

                  <div className="disiai-rec-meta">
                    <span>
                      <Gauge size={15} /> Keyakinan {confidence}%
                    </span>
                    <span
                      className={cn(
                        "disiai-switch-chip",
                        recommendation.modality_switch_detected && "detected"
                      )}
                    >
                      {recommendation.modality_switch_detected
                        ? `Switch ${recommendation.from_modality} -> ${recommendation.to_modality}`
                        : "Tetap di modalitas saat ini"}
                    </span>
                    {recommendation.explicit_modality ? (
                      <span className="disiai-switch-chip detected">
                        <WandSparkles size={15} /> Permintaan eksplisit:{" "}
                        {
                          MODALITY_META[
                            modeKey(recommendation.explicit_modality)
                          ].label
                        }
                      </span>
                    ) : null}
                    <span>
                      <ShieldCheck size={15} />{" "}
                      {result
                        ? result.decision === "accept"
                          ? "Disetujui"
                          : "Ditolak"
                        : "Butuh persetujuan"}
                    </span>
                  </div>

                  {showContext ? (
                    <div className="disiai-chip-row">
                      {IntentIcon ? (
                        <span className="disiai-chip">
                          <IntentIcon size={13} />
                          {intentMeta?.label ??
                            recommendation.detected_context.intent}
                        </span>
                      ) : null}
                      <span className="disiai-chip">
                        <Timer size={13} />
                        {URGENCY_LABEL[
                          recommendation.detected_context.urgency
                        ] ?? recommendation.detected_context.urgency}
                      </span>
                      {SituationIcon ? (
                        <span className="disiai-chip">
                          <SituationIcon size={13} />
                          {situationMeta?.label ??
                            recommendation.detected_context.situation}
                        </span>
                      ) : null}
                      <span className="disiai-chip">
                        <Wifi size={13} />
                        {BANDWIDTH_LABEL[bandwidth] ?? bandwidth}
                      </span>
                    </div>
                  ) : null}

                  {scoreEntries.length > 0 ? (
                    <div className="disiai-score-grid">
                      {scoreEntries.map(([modality, score]) => {
                        const meta = MODALITY_META[modeKey(modality)];
                        return (
                          <div className="disiai-score-row" key={modality}>
                            <span>{meta.label}</span>
                            <span className="disiai-score-track">
                              <span
                                className={cn("disiai-score-fill", meta.tone)}
                                style={{
                                  width: `${(score / maxScore) * 100}%`,
                                }}
                              />
                            </span>
                            <strong>{score.toFixed(2)}</strong>
                          </div>
                        );
                      })}
                    </div>
                  ) : null}

                  {result ? null : (
                    <div className="disiai-rec-actions">
                      <button
                        className="disiai-secondary-btn"
                        disabled={busy}
                        onClick={() => decide("reject")}
                        type="button"
                      >
                        Tetap di{" "}
                        {
                          MODALITY_META[modeKey(recommendation.from_modality)]
                            .label
                        }
                      </button>
                      <button
                        className="disiai-primary-btn"
                        disabled={busy}
                        onClick={() => decide("accept")}
                        type="button"
                      >
                        Setuju & pindah ke {recommendationMeta.label}
                        <ArrowRight size={16} />
                      </button>
                    </div>
                  )}

                  <p className="disiai-result-note">
                    Perpindahan baru dijalankan setelah kamu menekan tombol
                    persetujuan.
                  </p>
                </div>
              ) : null}

              {result ? (
                <div className="disiai-answer">
                  <span className="disiai-answer-label">
                    <CheckCircle2 size={15} />
                    Respons aktif | {activeMeta.label}
                  </span>
                  <p>{result.answer}</p>

                  {result.media.audio_url && activeModeKey !== "avatar" ? (
                    <AudioPlayer
                      key={result.media.audio_url}
                      src={mediaSrc(result.media.audio_url) ?? ""}
                      transcript={result.answer}
                    />
                  ) : null}

                  {activeModeKey === "avatar" &&
                  (result.media.video_url || result.media.audio_url) ? (
                    <AvatarPlayer
                      audioSrc={result.media.audio_url}
                      key={result.media.audio_url ?? result.media.video_url}
                      mock={result.media.mock}
                      transcript={result.answer}
                      videoSrc={result.media.video_url}
                    />
                  ) : null}

                  {result.media.voice_error || result.media.fallback ? (
                    <p className="disiai-video-note">
                      {result.media.voice_error ??
                        result.media.note ??
                        "Audio fallback digunakan."}
                    </p>
                  ) : null}

                  <div className="disiai-eval-strip">
                    <span>
                      <ShieldCheck size={14} />
                      {result.decision === "accept" ? "Diterima" : "Ditolak"} |
                      evaluation_log tersimpan
                    </span>
                    <span>
                      <Timer size={14} /> {result.switching_latency_ms} ms
                    </span>
                  </div>
                </div>
              ) : null}
            </div>

            <div className="disiai-chat-dock">
              <div className="disiai-mode-switcher">
                {MODALITIES.map((modality) => {
                  const meta = MODALITY_META[modality];
                  const Icon = meta.icon;
                  return (
                    <button
                      aria-pressed={inputModality === modality}
                      className={inputModality === modality ? "active" : ""}
                      disabled={busy}
                      key={modality}
                      onClick={() => {
                        changeModality(modality).catch(() => undefined);
                      }}
                      type="button"
                    >
                      <Icon size={14} /> {meta.label}
                    </button>
                  );
                })}
              </div>

              <div className="disiai-dock-input">
                {inputModality === "voice" ? (
                  <button
                    aria-label={
                      voiceListening
                        ? "Hentikan mikrofon"
                        : "Bicara lewat mikrofon"
                    }
                    aria-pressed={voiceListening}
                    className={cn(
                      "disiai-dock-orb disiai-dock-mic",
                      voiceListening && "listening"
                    )}
                    disabled={busy}
                    onClick={toggleVoiceInput}
                    title={
                      voiceListening
                        ? "Klik untuk berhenti mendengarkan"
                        : "Klik untuk bicara (Bahasa Indonesia)"
                    }
                    type="button"
                  >
                    {voiceListening ? <Pause size={16} /> : <Mic size={17} />}
                  </button>
                ) : (
                  <span className="disiai-dock-orb">
                    <Sparkles size={17} />
                  </span>
                )}
                <textarea
                  onChange={handleDraftChange}
                  onKeyDown={handleDraftKeyDown}
                  placeholder={
                    inputModality === "voice"
                      ? voiceListening
                        ? "Mendengarkan suara Anda..."
                        : "Klik ikon mikrofon untuk bicara, atau ketik transkrip..."
                      : "Tulis pesan untuk DISIAI..."
                  }
                  rows={1}
                  value={draft}
                />
                <span className="disiai-dock-hint">Ctrl + Enter</span>
                <button
                  aria-label="Kirim pesan"
                  className="disiai-send-btn"
                  disabled={!draft.trim() || busy}
                  onClick={() => analyze()}
                  type="button"
                >
                  <Send size={17} />
                </button>
              </div>
              {speechError ? (
                <p className="disiai-dock-note disiai-dock-error">
                  <AlertCircle size={13} /> {speechError}
                </p>
              ) : null}
              {pendingDecision ? (
                <p className="disiai-dock-note">
                  Rekomendasi sebelumnya belum diputuskan. Mengirim pesan baru
                  akan membatalkannya; perpindahan tidak dieksekusi.
                </p>
              ) : null}
              {pendingSwitch ? (
                <p className="disiai-dock-note">
                  Menunggu keputusanmu: pindah ke {pendingSwitchMeta?.label}.
                  Mengirim pesan baru akan membatalkan permintaan ini.
                </p>
              ) : null}
              {switchNotice ? (
                <p className="disiai-dock-note disiai-dock-notice">
                  <CheckCircle2 size={13} /> {switchNotice}
                  {undoTarget ? (
                    <button
                      className="disiai-dock-undo"
                      disabled={busy}
                      onClick={undoAutoSwitch}
                      type="button"
                    >
                      <RotateCcw size={12} /> Kembali ke{" "}
                      {MODALITY_META[undoTarget.from].label}
                    </button>
                  ) : null}
                </p>
              ) : null}
            </div>
          </div>
        ) : null}

        {page === "history" ? (
          <div className="disiai-page disiai-standard-page">
            <div className="disiai-page-title">
              <span className="disiai-kicker">
                <History size={15} /> Arsip percakapan
              </span>
              <h1>Riwayat</h1>
              <p>Lihat dan lanjutkan sesi yang sudah kamu jalani.</p>
            </div>
            <div className="disiai-search-bar">
              <Search size={18} />
              <input
                onChange={(event) => setHistoryQuery(event.target.value)}
                placeholder="Cari percakapan..."
                value={historyQuery}
              />
              <span>{filteredHistory.length} hasil</span>
            </div>
            <div className="disiai-filter-row">
              {["Semua", "Text", "Voice", "Avatar"].map((filter) => (
                <button
                  className={historyFilter === filter ? "active" : ""}
                  key={filter}
                  onClick={() => setHistoryFilter(filter)}
                  type="button"
                >
                  {filter}
                </button>
              ))}
            </div>
            <div className="disiai-history-groups">
              {historyDays.map((day) => {
                const items = filteredHistory.filter(
                  (item) => item.day === day
                );
                return (
                  <section key={day}>
                    <h3>{day}</h3>
                    {items.map((item) => {
                      const Icon = MODALITY_META[item.mode].icon;
                      return (
                        <button
                          className="disiai-recent-row disiai-history-item"
                          key={item.id}
                          onClick={() => openConversation(item)}
                          type="button"
                        >
                          <span className="disiai-recent-icon">
                            <Icon size={18} />
                          </span>
                          <span className="disiai-recent-copy">
                            <strong>{item.title}</strong>
                            <small>{item.preview}</small>
                          </span>
                          <ModePill mode={item.mode} />
                          <span className="disiai-recent-time">
                            {item.time}
                          </span>
                          <ChevronRight size={18} />
                        </button>
                      );
                    })}
                  </section>
                );
              })}
              {filteredHistory.length === 0 ? (
                <p className="disiai-empty-note">
                  {historyItems.length === 0
                    ? historyLoading
                      ? "Memuat riwayat percakapan..."
                      : "Belum ada percakapan tersimpan."
                    : "Tidak ada percakapan yang cocok."}
                </p>
              ) : null}
            </div>
          </div>
        ) : null}

        {page === "settings" ? (
          <div className="disiai-page disiai-standard-page">
            <div className="disiai-page-title">
              <span className="disiai-kicker">
                <Settings size={15} /> Ruang kerja
              </span>
              <h1>Pengaturan</h1>
              <p>Sesuaikan tampilan demo dan lihat status engine.</p>
            </div>
            <div className="disiai-settings-layout">
              <div className="disiai-settings-nav">
                <button
                  className={settingsTab === "preferensi" ? "active" : ""}
                  onClick={() => setSettingsTab("preferensi")}
                  type="button"
                >
                  Preferensi
                </button>
                <button
                  className={settingsTab === "engine" ? "active" : ""}
                  onClick={() => setSettingsTab("engine")}
                  type="button"
                >
                  Engine
                </button>
                <button
                  className={settingsTab === "tentang" ? "active" : ""}
                  onClick={() => setSettingsTab("tentang")}
                  type="button"
                >
                  Tentang
                </button>
              </div>
              <div className="disiai-settings-content">
                {settingsTab === "preferensi" ? (
                  <>
                <section className="disiai-settings-section">
                  <h2>Modalitas utama</h2>
                  <p>Pilih mode yang dipakai saat membuka percakapan baru.</p>
                  <div className="disiai-pref-grid">
                    {MODALITIES.map((modality) => {
                      const meta = MODALITY_META[modality];
                      const Icon = meta.icon;
                      return (
                        <button
                          className={inputModality === modality ? "active" : ""}
                          key={modality}
                          onClick={() => setInputModality(modality)}
                          type="button"
                        >
                          <Icon size={17} />
                          <span>
                            <strong>{meta.label}</strong>
                            <small>{meta.eyebrow}</small>
                          </span>
                          <Check
                            className={
                              inputModality === modality
                                ? "disiai-visible-check"
                                : ""
                            }
                            size={15}
                          />
                        </button>
                      );
                    })}
                  </div>
                </section>

                <section className="disiai-settings-section">
                  <h2>Tampilan demo</h2>
                  <p>Pengaturan ini hanya berlaku di browser ini.</p>
                  <div className="disiai-setting-row">
                    <span>
                      <strong>Tampilkan detail konteks</strong>
                      <small>Intent, urgensi, situasi, dan bandwidth.</small>
                    </span>
                    <button
                      aria-label="Tampilkan detail konteks"
                      className={cn("disiai-toggle", showContext && "on")}
                      onClick={() => setShowContext((value) => !value)}
                      type="button"
                    >
                      <span />
                    </button>
                  </div>
                  <div className="disiai-setting-row">
                    <span>
                      <strong>Animasi halus</strong>
                      <small>
                        Matkan jika kamu lebih nyaman tanpa gerakan.
                      </small>
                    </span>
                    <button
                      aria-label="Animasi halus"
                      className={cn("disiai-toggle", smoothMotion && "on")}
                      onClick={() => setSmoothMotion((value) => !value)}
                      type="button"
                    >
                      <span />
                    </button>
                  </div>
                </section>
                  </>
                ) : null}

                {settingsTab === "engine" ? (
                <section className="disiai-settings-section">
                  <h2>Engine & koneksi</h2>
                  <p>Status diambil dari endpoint /health.</p>
                  <div className="disiai-setting-row">
                    <span>
                      <strong>Model aktif</strong>
                      <small>{statusLabel}</small>
                    </span>
                    <Activity size={17} />
                  </div>
                  <div className="disiai-setting-row">
                    <span>
                      <strong>Provider</strong>
                      <small>{health?.llm_provider ?? "Tidak tersedia"}</small>
                    </span>
                    <Sparkles size={17} />
                  </div>
                  <div className="disiai-setting-row">
                    <span>
                      <strong>Status koneksi</strong>
                      <small>
                        {healthError
                          ? "Backend tidak terjangkau"
                          : (health?.status ?? "Memeriksa...")}
                      </small>
                    </span>
                    <Activity size={17} />
                  </div>
                  <div className="disiai-setting-row">
                    <span>
                      <strong>Bandwidth terdeteksi</strong>
                      <small>{BANDWIDTH_LABEL[bandwidth] ?? bandwidth}</small>
                    </span>
                    <Wifi size={17} />
                  </div>
                  <div className="disiai-setting-row">
                    <span>
                      <strong>Eksekusi perpindahan</strong>
                      <small>Manual | hanya setelah konfirmasi manusia.</small>
                    </span>
                    <ShieldCheck size={17} />
                  </div>
                </section>
                ) : null}

                {settingsTab === "tentang" ? (
                  <section className="disiai-settings-section">
                    <h2>Tentang DISIAI</h2>
                    <p>Prototipe skripsi routing multimodal adaptif.</p>
                    <div className="disiai-setting-row">
                      <span>
                        <strong>Fokus penelitian</strong>
                        <small>
                          Ekstraksi konteks, rule engine, guardrail LLM, dan
                          evaluasi HITL.
                        </small>
                      </span>
                      <Sparkles size={17} />
                    </div>
                    <div className="disiai-setting-row">
                      <span>
                        <strong>Mekanisme aman</strong>
                        <small>
                          Backend hanya merekomendasikan. Perpindahan berjalan
                          setelah Setuju atau Tolak.
                        </small>
                      </span>
                      <ShieldCheck size={17} />
                    </div>
                    <div className="disiai-setting-row">
                      <span>
                        <strong>Video avatar</strong>
                        <small>
                          Mock untuk prototipe. Lip-sync SadTalker masuk scope
                          lanjutan.
                        </small>
                      </span>
                      <UserRound size={17} />
                    </div>
                  </section>
                ) : null}

                <div className="disiai-save-row">
                  <CheckCircle2 size={16} />
                  Tersimpan lokal
                  <button
                    className="disiai-primary-btn"
                    onClick={() => setPage("home")}
                    type="button"
                  >
                    Kembali ke beranda
                  </button>
                </div>
              </div>
            </div>
          </div>
        ) : null}
      </main>

      <AnimatePresence>
        {wizardOpen ? (
          <motion.div
            animate={{ opacity: 1 }}
            className="disiai-backdrop"
            exit={{ opacity: 0 }}
            initial={{ opacity: 0 }}
          >
            <motion.div
              animate={{ opacity: 1, scale: 1, y: 0 }}
              className="disiai-wizard"
              exit={{ opacity: 0, scale: 0.98, y: 12 }}
              initial={{ opacity: 0, scale: 0.98, y: 12 }}
              role="dialog"
            >
              <div className="disiai-wizard-head">
                <div>
                  <span className="disiai-kicker">
                    <Sparkles size={15} /> Rekomendasi personal
                  </span>
                  <h2>
                    {wizardQuestion
                      ? "Ceritakan kebutuhanmu"
                      : recommendationMeta
                        ? `${recommendationMeta.label} paling cocok untukmu`
                        : "Menganalisis kebutuhanmu"}
                  </h2>
                </div>
                <button
                  aria-label="Tutup rekomendasi"
                  className="disiai-icon-btn"
                  onClick={() => setWizardOpen(false)}
                  type="button"
                >
                  <X size={20} />
                </button>
              </div>
              <div className="disiai-progress">
                <span style={{ width: `${wizardProgress}%` }} />
              </div>

              {wizardQuestion ? (
                <div className="disiai-wizard-body">
                  <p className="disiai-wizard-intro">
                    Pertanyaan {wizardStep} dari {WIZARD_QUESTIONS.length}.{" "}
                    {wizardQuestion.hint}
                  </p>
                  <fieldset className="disiai-fieldset">
                    <legend>{wizardQuestion.legend}</legend>
                    {wizardQuestion.options.map((option) => (
                      <label
                        className={
                          wizardAnswers[wizardQuestion.key] === option.value
                            ? "selected"
                            : ""
                        }
                        key={option.value}
                      >
                        <input
                          checked={
                            wizardAnswers[wizardQuestion.key] === option.value
                          }
                          name={wizardQuestion.key}
                          onChange={() =>
                            updateWizardAnswer(
                              wizardQuestion.key,
                              option.value
                            )
                          }
                          type="radio"
                        />
                        <span>{option.label}</span>
                        <Check size={17} />
                      </label>
                    ))}
                  </fieldset>
                </div>
              ) : (
                <div className="disiai-wizard-body">
                  {busy && !recommendation ? (
                    <div className="disiai-wizard-loading">
                      <Loader2 className="disiai-spin" size={20} />
                      <span>Engine sedang membaca situasimu...</span>
                    </div>
                  ) : null}
                  {error ? (
                    <div className="disiai-error">
                      <AlertCircle size={17} />
                      <span>{error}</span>
                    </div>
                  ) : null}
                  {recommendation &&
                  recommendationMeta &&
                  RecommendationIcon ? (
                    <>
                      <div className="disiai-result-hero">
                        <span
                          className={cn(
                            "disiai-mode-icon",
                            recommendationMeta.tone
                          )}
                        >
                          <RecommendationIcon size={26} />
                        </span>
                        <div>
                          <ModePill
                            mode={recommendation.recommended_modality}
                          />
                          <h3>
                            {
                              HEADLINE[
                                modeKey(recommendation.recommended_modality)
                              ]
                            }
                          </h3>
                          <p>{reason || recommendation.reason}</p>
                        </div>
                      </div>
                      <div className="disiai-wizard-reasons">
                        <div>
                          <Check size={17} />
                          <span>
                            <strong>Tujuan dan situasi</strong>
                            <small>
                              {wizardPurposeLabel} -{" "}
                              {wizardSituationLabel.toLowerCase()}.
                            </small>
                          </span>
                        </div>
                        <div>
                          <Check size={17} />
                          <span>
                            <strong>Kebutuhan respons</strong>
                            <small>
                              {wizardUrgencyLabel}, koneksi{" "}
                              {wizardBandwidthLabel.toLowerCase()},{" "}
                              {wizardTypingLabel.toLowerCase()}.
                            </small>
                          </span>
                        </div>
                        <div>
                          <Gauge size={17} />
                          <span>
                            <strong>Keyakinan engine</strong>
                            <small>
                              {confidence}% berdasarkan 5 jawaban.
                            </small>
                          </span>
                        </div>
                      </div>
                    </>
                  ) : null}
                  <p className="disiai-result-note">
                    Rekomendasi tidak mengikat - perpindahan tetap butuh
                    persetujuanmu.
                  </p>
                </div>
              )}

              <div className="disiai-wizard-footer">
                {wizardQuestion ? (
                  wizardStep > 1 ? (
                    <button
                      className="disiai-secondary-btn"
                      onClick={() => setWizardStep((step) => step - 1)}
                      type="button"
                    >
                      <ArrowLeft size={17} /> Kembali
                    </button>
                  ) : (
                    <button
                      className="disiai-secondary-btn"
                      onClick={() => setWizardOpen(false)}
                      type="button"
                    >
                      Lewati
                    </button>
                  )
                ) : (
                  <button
                    className="disiai-secondary-btn"
                    onClick={() => setWizardStep(WIZARD_QUESTIONS.length)}
                    type="button"
                  >
                    <ArrowLeft size={17} /> Kembali
                  </button>
                )}
                {wizardQuestion ? (
                  wizardStep < WIZARD_QUESTIONS.length ? (
                    <button
                      className="disiai-primary-btn"
                      onClick={() => setWizardStep((step) => step + 1)}
                      type="button"
                    >
                      Lanjut <ArrowRight size={17} />
                    </button>
                  ) : (
                    <button
                      className="disiai-primary-btn"
                      disabled={busy}
                      onClick={runWizard}
                      type="button"
                    >
                      Lihat rekomendasi <ArrowRight size={17} />
                    </button>
                  )
                ) : (
                  <button
                    className="disiai-primary-btn"
                    disabled={busy || !recommendation}
                    onClick={finishWizard}
                    type="button"
                  >
                    Mulai dengan {recommendationMeta?.label ?? "Text"}
                    <ArrowRight size={17} />
                  </button>
                )}
              </div>
            </motion.div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}
