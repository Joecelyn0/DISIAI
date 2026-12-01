"use client";

import { AnimatePresence, motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Code2,
  Cpu,
  Eye,
  Gauge,
  HelpCircle,
  Loader2,
  Lock,
  Mic,
  Pause,
  Play,
  Radio,
  RotateCcw,
  ScanText,
  ShieldCheck,
  Sliders,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Timer,
  Type,
  Users,
  Video,
  Volume2,
  Wifi,
  X,
  Zap,
} from "lucide-react";
import type { ChangeEvent, KeyboardEvent, MouseEvent } from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

type ModalityId = "text" | "voice" | "avatar";

type DetectedContext = {
  intent: string;
  urgency: string;
  situation: string;
  bandwidth: string;
  historical_preference: string | null;
  signals: string[];
};

type RecommendationData = {
  message_id: number;
  current_modality: string;
  detected_context: DetectedContext;
  recommended_modality: string;
  modality_switch_detected: boolean;
  from_modality: string;
  to_modality: string;
  reason: string;
  confidence: number;
  scores?: Record<string, number>;
  requires_user_confirmation: boolean;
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

type MediaResult = {
  audio_url?: string;
  video_url?: string;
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

type ModalityVisual = {
  label: string;
  icon: LucideIcon;
  tagline: string;
  hex: string;
  position: string;
  end: { x: string; y: string };
};

const MODALITY_VISUAL: Record<ModalityId, ModalityVisual> = {
  avatar: {
    end: { x: "50%", y: "84%" },
    hex: "#34d399",
    icon: Video,
    label: "AVATAR",
    position: "bottom-[9%] left-1/2 -translate-x-1/2",
    tagline: "Tatap muka virtual",
  },
  text: {
    end: { x: "11%", y: "18%" },
    hex: "#22d3ee",
    icon: Type,
    label: "TEXT",
    position: "left-[3%] top-[8%]",
    tagline: "Presisi & analisis",
  },
  voice: {
    end: { x: "89%", y: "18%" },
    hex: "#a78bfa",
    icon: Mic,
    label: "VOICE",
    position: "right-[3%] top-[8%]",
    tagline: "Cepat & hands-free",
  },
};

const MODALITIES: ModalityId[] = ["text", "voice", "avatar"];

const PIPELINE = [
  { icon: ScanText, id: 1, label: "EXTRACT" },
  { icon: Sliders, id: 2, label: "RULES" },
  { icon: BarChart3, id: 3, label: "SCORE" },
  { icon: ShieldCheck, id: 4, label: "HITL" },
] as const;

const EXAMPLES: { icon: LucideIcon; label: string; text: string }[] = [
  {
    icon: Mic,
    label: "Menyetir",
    text: "Sibuk menyetir, segera jawab singkat",
  },
  {
    icon: Code2,
    label: "Debug kode",
    text: "Tolong analisis kode Python ini dan jelaskan error-nya",
  },
  {
    icon: Eye,
    label: "Ruang publik",
    text: "Saya sedang di depan banyak orang, jangan tampilkan suara",
  },
  {
    icon: Users,
    label: "Wawancara",
    text: "Simulasi wawancara kerja, saya ingin latihan",
  },
];

const INTENT_META: Record<string, { label: string; icon: LucideIcon }> = {
  interpersonal: { icon: Users, label: "Interpersonal" },
  quick_question: { icon: HelpCircle, label: "Pertanyaan singkat" },
  technical: { icon: Code2, label: "Teknis / analitis" },
};

const URGENCY_META: Record<string, { label: string; color: string }> = {
  high: { color: "#fb7185", label: "TINGGI" },
  low: { color: "#34d399", label: "RENDAH" },
  medium: { color: "#fbbf24", label: "SEDANG" },
};

const SITUATION_META: Record<string, { label: string; icon: LucideIcon }> = {
  hands_free: { icon: Volume2, label: "Hands-free" },
  private: { icon: Lock, label: "Privat" },
  public: { icon: Eye, label: "Ruang publik" },
};

const BANDWIDTH_META: Record<string, { label: string; color: string }> = {
  high: { color: "#34d399", label: "TINGGI" },
  low: { color: "#fb7185", label: "RENDAH" },
  medium: { color: "#fbbf24", label: "SEDANG" },
  unknown: { color: "#64748b", label: "UNKNOWN" },
};

const WAVEFORM = Array.from({ length: 34 }, (_, index) => ({
  height: 0.22 + ((Math.sin(index * 1.73) + 1) / 2) * 0.72,
  id: `bar-${index}`,
  offset: index % 7,
}));

function visualFor(id: string): ModalityVisual {
  const visual = MODALITY_VISUAL[id as ModalityId];
  if (visual) {
    return visual;
  }
  return {
    end: { x: "50%", y: "50%" },
    hex: "#94a3b8",
    icon: Sparkles,
    label: id.toUpperCase(),
    position: "left-1/2 top-1/2",
    tagline: "Modalitas",
  };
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

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const response = await fetch(url, {
    body: JSON.stringify(body),
    headers: { "Content-Type": "application/json" },
    method: "POST",
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error ?? JSON.stringify(data));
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

function PanelHeading({
  index,
  title,
  note,
}: {
  index: string;
  title: string;
  note: string;
}) {
  return (
    <div className="flex items-start justify-between gap-3 border-white/10 border-b pb-3">
      <div className="flex items-center gap-2.5">
        <span className="font-mono text-[10px] tracking-widest text-cyan-300/70">
          {index}
        </span>
        <h2 className="font-mono text-xs font-semibold tracking-[0.18em] text-white uppercase">
          {title}
        </h2>
      </div>
      <span className="text-right font-mono text-[9px] tracking-wider text-slate-500 uppercase">
        {note}
      </span>
    </div>
  );
}

function Telemetry({
  label,
  value,
  color,
  level,
  icon: Icon,
}: {
  label: string;
  value: string;
  color: string;
  level: number;
  icon: LucideIcon;
}) {
  return (
    <div className="rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2">
      <div className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 font-mono text-[9px] tracking-widest text-slate-500 uppercase">
          <Icon className="size-3" style={{ color }} />
          {label}
        </span>
        <span
          className="font-mono text-[10px] font-semibold tracking-wider"
          style={{ color }}
        >
          {value}
        </span>
      </div>
      <div className="mt-2 flex gap-1">
        {[0, 1, 2, 3].map((bar) => (
          <span
            className="h-1 flex-1 rounded-full transition-colors duration-500"
            key={bar}
            style={{
              background: bar < level ? color : "rgba(148,163,184,0.14)",
              boxShadow: bar < level ? `0 0 8px ${color}66` : "none",
            }}
          />
        ))}
      </div>
    </div>
  );
}

function AudioPlayer({ src, transcript }: { src: string; transcript: string }) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(0);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) {
      return;
    }
    const onTime = () => setProgress(audio.currentTime);
    const onMeta = () => setDuration(audio.duration || 0);
    const onEnd = () => setPlaying(false);
    audio.addEventListener("timeupdate", onTime);
    audio.addEventListener("loadedmetadata", onMeta);
    audio.addEventListener("ended", onEnd);
    return () => {
      audio.removeEventListener("timeupdate", onTime);
      audio.removeEventListener("loadedmetadata", onMeta);
      audio.removeEventListener("ended", onEnd);
    };
  }, []);

  const toggle = useCallback(() => {
    const audio = audioRef.current;
    if (!audio) {
      return;
    }
    if (playing) {
      audio.pause();
      setPlaying(false);
      return;
    }
    audio
      .play()
      .then(() => setPlaying(true))
      .catch(() => setPlaying(false));
  }, [playing]);

  const seek = useCallback((event: ChangeEvent<HTMLInputElement>) => {
    const audio = audioRef.current;
    if (!audio) {
      return;
    }
    const { value } = event.target;
    audio.currentTime = Number(value);
    setProgress(Number(value));
  }, []);

  return (
    <div className="rounded-xl border border-violet-300/20 bg-violet-400/[0.04] p-3.5">
      <div className="flex items-center gap-3.5">
        <motion.button
          aria-label={playing ? "Jeda audio" : "Putar audio"}
          className="grid size-11 shrink-0 place-items-center rounded-full border border-violet-300/30 bg-violet-400/15 text-violet-200 transition hover:bg-violet-400/25 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet-300"
          onClick={toggle}
          whileHover={{ scale: 1.06 }}
          whileTap={{ scale: 0.95 }}
        >
          {playing ? (
            <Pause className="size-4" />
          ) : (
            <Play className="ml-0.5 size-4" />
          )}
        </motion.button>
        <div className="min-w-0 flex-1">
          <div className="flex h-8 items-center gap-[3px]">
            {WAVEFORM.map((bar) => (
              <motion.span
                animate={{ opacity: playing ? [0.35, 1, 0.35] : 0.5 }}
                className="w-full flex-1 rounded-full bg-violet-300/70"
                key={bar.id}
                style={{ height: `${bar.height * 100}%` }}
                transition={{
                  delay: bar.offset * 0.06,
                  duration: 0.7 + bar.offset * 0.16,
                  ease: "easeInOut",
                  repeat: playing ? Number.POSITIVE_INFINITY : 0,
                }}
              />
            ))}
          </div>
          <div className="mt-1 flex items-center justify-between font-mono text-[10px] tracking-wider text-slate-500 tabular-nums">
            <span>{formatTime(progress)}</span>
            <span>{formatTime(duration)}</span>
          </div>
        </div>
      </div>
      <input
        aria-label="Posisi audio"
        className="mt-2 h-1 w-full cursor-pointer accent-violet-400"
        max={duration || 0}
        min={0}
        onChange={seek}
        step={0.1}
        type="range"
        value={progress}
      />
      <audio className="hidden" preload="metadata" ref={audioRef} src={src}>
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

export function RoutingDemo() {
  const conversationId = useRef<string | null>(null);
  const [text, setText] = useState("");
  const [inputModality, setInputModality] = useState<ModalityId>("text");
  const [bandwidth, setBandwidth] = useState("unknown");
  const [health, setHealth] = useState<HealthData | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [recommendation, setRecommendation] =
    useState<RecommendationData | null>(null);
  const [result, setResult] = useState<ConfirmData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [traceStep, setTraceStep] = useState(0);

  useEffect(() => {
    setBandwidth(detectBandwidth());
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
    };
  }, []);

  useEffect(() => {
    if (!busy || recommendation) {
      return;
    }
    setTraceStep(1);
    const timers = [1, 2, 3].map((step) =>
      window.setTimeout(() => setTraceStep(step + 1), step * 520)
    );
    return () => {
      for (const timer of timers) {
        window.clearTimeout(timer);
      }
    };
  }, [busy, recommendation]);

  const getConversationId = useCallback(() => {
    if (!conversationId.current) {
      conversationId.current = `disiai-${crypto.randomUUID()}`;
    }
    return conversationId.current;
  }, []);

  const analyze = useCallback(async () => {
    if (!text.trim()) {
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);
    setRecommendation(null);
    setTraceStep(0);
    try {
      const data = await postJson<RecommendationData>("/api/disiai/recommend", {
        bandwidth,
        conversation_id: getConversationId(),
        input_modality: inputModality,
        text,
      });
      setRecommendation(data);
      setTraceStep(4);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Analisis gagal");
    } finally {
      setBusy(false);
    }
  }, [bandwidth, getConversationId, inputModality, text]);

  const decide = useCallback(
    async (decision: "accept" | "reject") => {
      if (!recommendation) {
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
        setResult(data);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Konfirmasi gagal");
      } finally {
        setBusy(false);
      }
    },
    [getConversationId, recommendation]
  );

  const reset = useCallback(() => {
    setText("");
    setRecommendation(null);
    setResult(null);
    setError(null);
    setTraceStep(0);
    conversationId.current = null;
  }, []);

  const applyExample = useCallback((example: string) => {
    setText(example);
    setRecommendation(null);
    setResult(null);
    setError(null);
    setTraceStep(0);
  }, []);

  const changeModality = useCallback((modality: ModalityId) => {
    setInputModality(modality);
    setRecommendation(null);
    setResult(null);
    setTraceStep(0);
  }, []);

  const handleModalityClick = useCallback(
    (event: MouseEvent<HTMLButtonElement>) => {
      const { modality } = event.currentTarget.dataset;
      if (modality) {
        changeModality(modality as ModalityId);
      }
    },
    [changeModality]
  );

  const handleExampleClick = useCallback(
    (event: MouseEvent<HTMLButtonElement>) => {
      const { example } = event.currentTarget.dataset;
      if (example) {
        applyExample(example);
      }
    },
    [applyExample]
  );

  const handleTextChange = useCallback(
    (event: ChangeEvent<HTMLTextAreaElement>) => {
      setText(event.target.value);
    },
    []
  );

  const handleKeyDown = useCallback(
    (event: KeyboardEvent<HTMLTextAreaElement>) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        analyze();
      }
    },
    [analyze]
  );

  const accept = useCallback(() => decide("accept"), [decide]);
  const reject = useCallback(() => decide("reject"), [decide]);

  const stage = result ? 5 : recommendation ? 4 : busy ? traceStep : 0;
  const toVisual = recommendation
    ? visualFor(recommendation.to_modality)
    : null;
  const fromVisual = recommendation
    ? visualFor(recommendation.from_modality)
    : null;
  const reason = recommendation
    ? (recommendation.reason.split("Skor:")[0] ?? recommendation.reason).trim()
    : "";
  const intentMeta = recommendation
    ? (INTENT_META[recommendation.detected_context.intent] ?? {
        icon: Sparkles,
        label: recommendation.detected_context.intent,
      })
    : null;
  const situationMeta = recommendation
    ? (SITUATION_META[recommendation.detected_context.situation] ?? {
        icon: Eye,
        label: recommendation.detected_context.situation,
      })
    : null;
  const IntentIcon = intentMeta?.icon;
  const SituationIcon = situationMeta?.icon;
  const bandwidthMeta = BANDWIDTH_META[bandwidth] ?? BANDWIDTH_META.unknown;
  const urgency = recommendation
    ? (URGENCY_META[recommendation.detected_context.urgency] ?? {
        color: "#94a3b8",
        label: recommendation.detected_context.urgency.toUpperCase(),
      })
    : null;
  const highlightId = result
    ? result.decision === "accept"
      ? result.active_modality
      : (recommendation?.from_modality ?? inputModality)
    : (recommendation?.to_modality ?? inputModality);
  const accepted = result?.decision === "accept";
  const resultVisual = result ? visualFor(result.active_modality) : null;
  const maxScore = Math.max(
    ...Object.values(recommendation?.scores ?? { text: 0.01 }),
    0.01
  );

  return (
    <div className="disiai-lab relative min-h-dvh overflow-hidden bg-[#05070f] text-slate-200 selection:bg-cyan-300/25">
      <div
        aria-hidden="true"
        className="disiai-grid pointer-events-none absolute inset-0"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-48 left-1/2 size-[40rem] -translate-x-1/2 rounded-full bg-cyan-500/10 blur-[130px]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute right-[-12rem] top-1/3 size-[32rem] rounded-full bg-violet-600/10 blur-[130px]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute bottom-[-14rem] left-[-8rem] size-[30rem] rounded-full bg-emerald-500/10 blur-[130px]"
      />

      <div className="relative mx-auto w-full max-w-7xl px-4 py-6 sm:px-8 lg:py-9">
        <header className="flex flex-wrap items-center justify-between gap-4 border-white/10 border-b pb-5">
          <div className="flex items-center gap-3">
            <div className="relative grid size-10 place-items-center rounded-xl border border-cyan-300/30 bg-cyan-400/10 shadow-[0_0_24px_rgba(34,211,238,0.12)]">
              <Activity className="size-5 text-cyan-300" />
              <span className="absolute -right-0.5 -top-0.5 size-2 rounded-full bg-emerald-400 shadow-[0_0_10px_#34d399]" />
            </div>
            <div>
              <p className="font-mono text-[10px] tracking-[0.3em] text-cyan-300/80 uppercase">
                DISIAI / LAB 04
              </p>
              <p className="text-sm font-semibold tracking-tight text-white">
                Adaptive Modality Router
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] tracking-wider uppercase">
            <EngineStatus health={health} offline={healthError} />
            <span className="rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-slate-400">
              BW&nbsp;
              <span style={{ color: bandwidthMeta.color }}>
                {bandwidthMeta.label}
              </span>
            </span>
            <span className="rounded-full border border-emerald-300/20 bg-emerald-400/5 px-3 py-1.5 text-emerald-300/80">
              EXEC: MANUAL
            </span>
          </div>
        </header>

        <section className="grid gap-6 py-8 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:py-11">
          <div>
            <motion.p
              animate={{ opacity: 1, y: 0 }}
              className="font-mono text-[10px] tracking-[0.34em] text-violet-300/80 uppercase"
              initial={{ opacity: 0, y: 8 }}
              transition={{ duration: 0.5 }}
            >
              Human-in-the-loop routing engine
            </motion.p>
            <motion.h1
              animate={{ opacity: 1, y: 0 }}
              className="mt-3 max-w-3xl text-balance text-4xl leading-[1.06] font-semibold tracking-tight text-white sm:text-5xl lg:text-6xl"
              initial={{ opacity: 0, y: 14 }}
              transition={{ delay: 0.08, duration: 0.55 }}
            >
              Satu percakapan,{" "}
              <span className="bg-gradient-to-r from-cyan-300 via-violet-300 to-emerald-300 bg-clip-text text-transparent">
                tiga jalur ekspresi.
              </span>
            </motion.h1>
            <motion.p
              animate={{ opacity: 1, y: 0 }}
              className="mt-4 max-w-2xl text-sm leading-relaxed text-slate-400 sm:text-base"
              initial={{ opacity: 0, y: 14 }}
              transition={{ delay: 0.16, duration: 0.55 }}
            >
              Engine membaca urgensi, situasi, bandwidth, dan preferensi lalu
              menyalakan jalur Text, Voice, atau Avatar. Perpindahan hanya
              terjadi setelah kamu menekan tombol persetujuan.
            </motion.p>
          </div>
          <div className="flex gap-5 font-mono text-[10px] tracking-widest text-slate-500 uppercase sm:gap-8">
            <div>
              <p className="text-2xl font-semibold text-white sm:text-3xl">
                03
              </p>
              <p className="mt-1">Modality</p>
            </div>
            <div>
              <p className="text-2xl font-semibold text-white sm:text-3xl">
                01
              </p>
              <p className="mt-1">Engine</p>
            </div>
            <div>
              <p className="text-2xl font-semibold text-emerald-300 sm:text-3xl">
                ON
              </p>
              <p className="mt-1">HITL</p>
            </div>
          </div>
        </section>

        <AnimatePresence>
          {error ? (
            <motion.div
              animate={{ height: "auto", opacity: 1 }}
              className="mb-5 flex items-start gap-2.5 overflow-hidden rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
              exit={{ height: 0, opacity: 0 }}
              initial={{ height: 0, opacity: 0 }}
            >
              <AlertCircle className="mt-0.5 size-4 shrink-0" />
              <span>{error}</span>
              <button
                aria-label="Tutup pesan error"
                className="ml-auto rounded p-0.5 hover:bg-white/10"
                onClick={reset}
                type="button"
              >
                <X className="size-4" />
              </button>
            </motion.div>
          ) : null}
        </AnimatePresence>

        <div className="grid gap-5 lg:grid-cols-[340px_minmax(0,1fr)] xl:grid-cols-[380px_minmax(0,1fr)]">
          <section className="rounded-2xl border border-white/[0.08] bg-white/[0.025] p-5 backdrop-blur-xl">
            <PanelHeading
              index="01"
              note="input console"
              title="Sinyal masuk"
            />

            <p className="mt-5 font-mono text-[9px] tracking-[0.24em] text-slate-500 uppercase">
              Modalitas awal
            </p>
            <div className="mt-2 grid grid-cols-3 gap-2">
              {MODALITIES.map((modality) => {
                const visual = MODALITY_VISUAL[modality];
                const Icon = visual.icon;
                const selected = inputModality === modality;
                return (
                  <motion.button
                    aria-pressed={selected}
                    className={cn(
                      "flex flex-col items-center gap-2 rounded-xl border px-2 py-3 text-center transition-colors focus-visible:outline-2 focus-visible:outline-offset-2",
                      selected
                        ? "bg-white/[0.05]"
                        : "bg-transparent hover:bg-white/[0.03]"
                    )}
                    data-modality={modality}
                    key={modality}
                    onClick={handleModalityClick}
                    style={{
                      borderColor: selected
                        ? `${visual.hex}80`
                        : "rgba(255,255,255,0.09)",
                      outlineColor: visual.hex,
                    }}
                    type="button"
                    whileHover={{ y: -2 }}
                    whileTap={{ scale: 0.97 }}
                  >
                    <Icon
                      className="size-4"
                      style={{ color: selected ? visual.hex : "#64748b" }}
                    />
                    <span
                      className="font-mono text-[9px] tracking-widest"
                      style={{ color: selected ? visual.hex : "#94a3b8" }}
                    >
                      {visual.label}
                    </span>
                  </motion.button>
                );
              })}
            </div>

            <p className="mt-5 font-mono text-[9px] tracking-[0.24em] text-slate-500 uppercase">
              Pesan / konteks implisit
            </p>
            <div className="group relative mt-2">
              <textarea
                className="min-h-32 w-full resize-none rounded-xl border border-white/10 bg-black/30 px-3.5 py-3 text-sm leading-relaxed text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-cyan-300/40 focus:shadow-[0_0_0_3px_rgba(34,211,238,0.08)]"
                onChange={handleTextChange}
                onKeyDown={handleKeyDown}
                placeholder="Contoh: Sibuk menyetir, segera jawab singkat..."
                value={text}
              />
              <span className="pointer-events-none absolute bottom-2.5 right-3 font-mono text-[9px] text-slate-600 group-focus-within:text-cyan-300/60">
                ⌘↵
              </span>
            </div>
            <div className="mt-1.5 flex items-center justify-between font-mono text-[9px] tracking-wider text-slate-600 uppercase">
              <span>{text.length} char</span>
              {text || recommendation || result ? (
                <button
                  className="inline-flex items-center gap-1 rounded px-1 py-0.5 transition hover:text-slate-300 focus-visible:outline-1 focus-visible:outline-cyan-300"
                  onClick={reset}
                  type="button"
                >
                  <RotateCcw className="size-3" />
                  Reset
                </button>
              ) : null}
            </div>

            <p className="mt-4 font-mono text-[9px] tracking-[0.24em] text-slate-500 uppercase">
              Skenario cepat
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {EXAMPLES.map((example) => {
                const Icon = example.icon;
                return (
                  <button
                    className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.02] px-2.5 py-1.5 font-mono text-[10px] tracking-wide text-slate-400 transition hover:border-cyan-300/30 hover:text-cyan-200 focus-visible:outline-1 focus-visible:outline-cyan-300"
                    data-example={example.text}
                    key={example.label}
                    onClick={handleExampleClick}
                    type="button"
                  >
                    <Icon className="size-3" />
                    {example.label}
                  </button>
                );
              })}
            </div>

            <motion.button
              className="mt-5 flex w-full items-center justify-center gap-2 rounded-xl border border-cyan-300/40 bg-gradient-to-r from-cyan-400/15 to-violet-400/15 px-4 py-3.5 font-mono text-xs font-semibold tracking-[0.18em] text-cyan-100 uppercase shadow-[0_0_30px_rgba(34,211,238,0.08)] transition hover:border-cyan-300/70 hover:from-cyan-400/25 hover:to-violet-400/25 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-300"
              disabled={busy || !text.trim()}
              onClick={analyze}
              type="button"
              whileHover={busy || !text.trim() ? undefined : { scale: 1.015 }}
              whileTap={busy || !text.trim() ? undefined : { scale: 0.985 }}
            >
              {busy && !recommendation ? (
                <>
                  <Loader2 className="size-4 animate-spin" />
                  Menganalisis
                </>
              ) : (
                <>
                  <Zap className="size-4" />
                  Jalankan engine
                  <ArrowRight className="size-4" />
                </>
              )}
            </motion.button>

            <div className="mt-5 border-t border-white/10 pt-4">
              <p className="font-mono text-[9px] tracking-[0.24em] text-slate-500 uppercase">
                Pipeline
              </p>
              <ol className="mt-3 grid grid-cols-4 gap-1.5">
                {PIPELINE.map((step) => {
                  const Icon = step.icon;
                  const done = stage > step.id;
                  const active = stage === step.id;
                  return (
                    <li
                      className={cn(
                        "rounded-lg border px-1.5 py-2 text-center transition-all duration-300",
                        done && "border-emerald-300/25 bg-emerald-400/[0.06]",
                        active &&
                          "border-cyan-300/50 bg-cyan-400/10 shadow-[0_0_16px_rgba(34,211,238,0.12)]",
                        !done && !active && "border-white/[0.07] bg-transparent"
                      )}
                      key={step.id}
                    >
                      <Icon
                        className={cn(
                          "mx-auto size-3.5",
                          done && "text-emerald-300",
                          active && "text-cyan-300",
                          !done && !active && "text-slate-600"
                        )}
                      />
                      <span
                        className={cn(
                          "mt-1.5 block font-mono text-[8px] tracking-wider",
                          done && "text-emerald-300/80",
                          active && "text-cyan-200",
                          !done && !active && "text-slate-600"
                        )}
                      >
                        {step.label}
                      </span>
                    </li>
                  );
                })}
              </ol>
            </div>
          </section>

          <section className="relative overflow-hidden rounded-2xl border border-white/[0.08] bg-[#070b15]/80 p-4 backdrop-blur-xl sm:p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-[10px] tracking-widest text-cyan-300/70">
                  02
                </span>
                <h2 className="font-mono text-xs font-semibold tracking-[0.18em] text-white uppercase">
                  Routing map
                </h2>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 font-mono text-[9px] tracking-widest text-slate-400 uppercase">
                <span className="size-1.5 animate-pulse rounded-full bg-emerald-400" />
                Live telemetry
              </span>
            </div>

            <div className="relative mt-3 h-[420px] overflow-hidden rounded-xl border border-white/[0.06] bg-[#04060d]/70 sm:h-[470px]">
              <div
                aria-hidden="true"
                className="disiai-map-grid pointer-events-none absolute inset-0"
              />
              <div className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-cyan-400/[0.05] to-transparent" />

              <svg
                aria-hidden="true"
                className="absolute inset-0 size-full"
                preserveAspectRatio="none"
              >
                {MODALITIES.map((id) => {
                  const visual = MODALITY_VISUAL[id];
                  const lit = highlightId === id;
                  return (
                    <g key={id}>
                      <line
                        stroke="rgba(148,163,184,0.16)"
                        strokeDasharray="3 7"
                        strokeWidth="1"
                        x1="50%"
                        x2={visual.end.x}
                        y1="44%"
                        y2={visual.end.y}
                      />
                      {lit ? (
                        <>
                          <motion.line
                            animate={{ opacity: 0.95, pathLength: 1 }}
                            initial={{ opacity: 0, pathLength: 0 }}
                            key={`draw-${id}-${highlightId}`}
                            stroke={visual.hex}
                            strokeLinecap="round"
                            strokeWidth="2.5"
                            style={{
                              filter: `drop-shadow(0 0 6px ${visual.hex})`,
                            }}
                            transition={{ duration: 0.75, ease: "easeOut" }}
                            x1="50%"
                            x2={visual.end.x}
                            y1="44%"
                            y2={visual.end.y}
                          />
                          <motion.line
                            animate={{ strokeDashoffset: [0, -32] }}
                            key={`flow-${id}-${highlightId}`}
                            stroke="#ffffff"
                            strokeDasharray="2 30"
                            strokeLinecap="round"
                            strokeWidth="2"
                            transition={{
                              duration: 1.4,
                              ease: "linear",
                              repeat: Number.POSITIVE_INFINITY,
                            }}
                            x1="50%"
                            x2={visual.end.x}
                            y1="44%"
                            y2={visual.end.y}
                          />
                        </>
                      ) : null}
                    </g>
                  );
                })}
              </svg>

              <div className="pointer-events-none absolute left-3 top-3 flex flex-col gap-1 font-mono text-[9px] leading-relaxed tracking-wider text-slate-600 uppercase">
                <span>NODE 01 — 03</span>
                <span>MODE: AUTO-DETECT</span>
              </div>

              <div className="absolute left-1/2 top-[44%] -translate-x-1/2 -translate-y-1/2">
                <div className="relative grid size-28 place-items-center">
                  <motion.span
                    animate={{ rotate: 360 }}
                    aria-hidden="true"
                    className="absolute inset-0 rounded-full border border-dashed border-cyan-300/20"
                    transition={{
                      duration: busy ? 4 : 18,
                      ease: "linear",
                      repeat: Number.POSITIVE_INFINITY,
                    }}
                  />
                  <motion.span
                    animate={{ opacity: [0.6, 0.1, 0.6], scale: [1, 1.12, 1] }}
                    aria-hidden="true"
                    className="absolute inset-3 rounded-full border border-cyan-300/25"
                    transition={{
                      duration: busy ? 1.1 : 2.8,
                      ease: "easeInOut",
                      repeat: Number.POSITIVE_INFINITY,
                    }}
                  />
                  <div className="relative grid size-20 place-items-center rounded-full border border-cyan-300/40 bg-[#080f1c] text-center shadow-[0_0_40px_rgba(34,211,238,0.18)]">
                    <div>
                      <Cpu
                        className={cn(
                          "mx-auto size-5",
                          busy ? "text-cyan-200" : "text-cyan-300"
                        )}
                      />
                      <span className="mt-1 block font-mono text-[8px] tracking-[0.18em] text-slate-400">
                        ENGINE
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {MODALITIES.map((id) => {
                const visual = MODALITY_VISUAL[id];
                const Icon = visual.icon;
                const selected = inputModality === id;
                const recommended = recommendation?.to_modality === id;
                const lit = highlightId === id;
                const score = recommendation?.scores?.[id];
                return (
                  <motion.button
                    aria-label={`Pilih modalitas ${visual.label} sebagai input`}
                    aria-pressed={selected}
                    className={cn(
                      "absolute z-10 flex w-[112px] flex-col items-center gap-1.5 rounded-xl border px-2.5 py-3 text-center backdrop-blur-md transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 sm:w-[126px]",
                      lit ? "bg-black/60" : "bg-black/30 hover:bg-black/50"
                    )}
                    data-modality={id}
                    key={id}
                    onClick={handleModalityClick}
                    style={{
                      borderColor: lit
                        ? `${visual.hex}aa`
                        : "rgba(255,255,255,0.12)",
                      boxShadow: lit ? `0 0 24px ${visual.hex}33` : "none",
                      outlineColor: visual.hex,
                      ...(id === "text"
                        ? { left: "3%", top: "8%" }
                        : id === "voice"
                          ? { right: "3%", top: "8%" }
                          : {
                              bottom: "9%",
                              left: "50%",
                              transform: "translateX(-50%)",
                            }),
                    }}
                    type="button"
                    whileHover={{ scale: 1.04, y: -2 }}
                    whileTap={{ scale: 0.97 }}
                  >
                    {recommended ? (
                      <motion.span
                        animate={{ opacity: [0.8, 0.2, 0.8], scale: 1 }}
                        aria-hidden="true"
                        className="absolute -inset-1 rounded-2xl border"
                        initial={{ opacity: 0, scale: 0.9 }}
                        style={{ borderColor: `${visual.hex}80` }}
                        transition={{
                          duration: 2,
                          ease: "easeInOut",
                          repeat: Number.POSITIVE_INFINITY,
                        }}
                      />
                    ) : null}
                    <span
                      className="grid size-9 place-items-center rounded-lg border"
                      style={{
                        background: `${visual.hex}18`,
                        borderColor: `${visual.hex}55`,
                      }}
                    >
                      <Icon className="size-4" style={{ color: visual.hex }} />
                    </span>
                    <span
                      className="font-mono text-[10px] font-semibold tracking-[0.16em]"
                      style={{ color: visual.hex }}
                    >
                      {visual.label}
                    </span>
                    <span className="text-[10px] leading-tight text-slate-500">
                      {visual.tagline}
                    </span>
                    {score === undefined ? null : (
                      <span className="mt-0.5 font-mono text-[9px] text-slate-400 tabular-nums">
                        SCORE {score.toFixed(2)}
                      </span>
                    )}
                    {selected ? (
                      <span className="absolute right-1.5 top-1.5 size-1.5 rounded-full bg-white/70" />
                    ) : null}
                  </motion.button>
                );
              })}

              <div className="absolute bottom-3 left-3 flex items-center gap-1.5 font-mono text-[9px] tracking-wider text-slate-600 uppercase">
                <Radio className="size-3" />
                {busy ? "scanning context..." : "standby"}
              </div>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              <Telemetry
                color={urgency?.color ?? "#64748b"}
                icon={Zap}
                label="Urgensi"
                level={
                  recommendation
                    ? (({ high: 4, low: 1, medium: 2 } as const)[
                        recommendation.detected_context.urgency as
                          | "low"
                          | "medium"
                          | "high"
                      ] ?? 1)
                    : 1
                }
                value={urgency?.label ?? "—"}
              />
              <Telemetry
                color={bandwidthMeta.color}
                icon={Wifi}
                label="Bandwidth"
                level={
                  ({ high: 4, low: 1, medium: 2, unknown: 1 } as const)[
                    bandwidth as "low" | "medium" | "high" | "unknown"
                  ] ?? 1
                }
                value={bandwidthMeta.label}
              />
              <Telemetry
                color="#a78bfa"
                icon={Gauge}
                label="Confidence"
                level={
                  recommendation
                    ? Math.max(1, Math.round(recommendation.confidence * 4))
                    : 1
                }
                value={
                  recommendation
                    ? `${Math.round(recommendation.confidence * 100)}%`
                    : "—"
                }
              />
              <Telemetry
                color="#34d399"
                icon={Timer}
                label="Latency"
                level={
                  result
                    ? Math.min(
                        4,
                        Math.max(
                          1,
                          Math.round(result.switching_latency_ms / 4000)
                        )
                      )
                    : 1
                }
                value={result ? `${result.switching_latency_ms}ms` : "—"}
              />
            </div>

            <div className="mt-3 flex min-h-11 items-center gap-2 rounded-xl border border-white/[0.07] bg-black/25 px-3.5 py-2.5">
              <AnimatePresence mode="wait">
                {result ? (
                  <motion.div
                    animate={{ opacity: 1, y: 0 }}
                    className="flex w-full flex-wrap items-center gap-2 font-mono text-[10px] tracking-wider uppercase"
                    exit={{ opacity: 0, y: -6 }}
                    initial={{ opacity: 0, y: 6 }}
                    key="result-strip"
                  >
                    <CheckCircle2
                      className="size-4"
                      style={{ color: accepted ? "#34d399" : "#fb7185" }}
                    />
                    <span className="text-slate-400">
                      {accepted ? "Switch dieksekusi" : "Switch ditolak"}
                    </span>
                    <ArrowRight className="size-3 text-slate-600" />
                    <span style={{ color: resultVisual?.hex }}>
                      {resultVisual?.label}
                    </span>
                    <span className="ml-auto text-slate-600">
                      {accepted ? "approved" : "stay on source"}
                    </span>
                  </motion.div>
                ) : recommendation ? (
                  <motion.div
                    animate={{ opacity: 1, y: 0 }}
                    className="flex w-full flex-wrap items-center gap-2 font-mono text-[10px] tracking-wider uppercase"
                    exit={{ opacity: 0, y: -6 }}
                    initial={{ opacity: 0, y: 6 }}
                    key="recommend-strip"
                  >
                    <Sparkles className="size-4 text-amber-300" />
                    <span className="text-slate-400">
                      {recommendation.modality_switch_detected
                        ? "Switch terdeteksi"
                        : "Tetap di modalitas"}
                    </span>
                    <span style={{ color: fromVisual?.hex }}>
                      {fromVisual?.label}
                    </span>
                    <ArrowRight className="size-3 text-slate-600" />
                    <span style={{ color: toVisual?.hex }}>
                      {toVisual?.label}
                    </span>
                    <span className="ml-auto text-amber-300/80">
                      awaiting approval
                    </span>
                  </motion.div>
                ) : (
                  <motion.span
                    animate={{ opacity: 1 }}
                    className="font-mono text-[10px] tracking-wider text-slate-600 uppercase"
                    exit={{ opacity: 0 }}
                    initial={{ opacity: 0 }}
                    key="idle-strip"
                  >
                    Kirim sinyal untuk mengaktifkan routing map
                  </motion.span>
                )}
              </AnimatePresence>
            </div>
          </section>
        </div>

        <AnimatePresence mode="wait">
          {result ? (
            <motion.section
              animate={{ opacity: 1, y: 0 }}
              className="mt-5 grid gap-5 rounded-2xl border border-white/[0.08] bg-white/[0.025] p-5 backdrop-blur-xl lg:grid-cols-[minmax(0,1fr)_320px]"
              exit={{ opacity: 0, y: -10 }}
              initial={{ opacity: 0, y: 18 }}
              key="result"
              transition={{ duration: 0.35 }}
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[10px] tracking-widest text-emerald-300/80">
                      03
                    </span>
                    <h2 className="font-mono text-xs font-semibold tracking-[0.18em] text-white uppercase">
                      Respons aktif
                    </h2>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5 font-mono text-[9px] tracking-wider uppercase">
                    <span
                      className="rounded-full border px-2.5 py-1"
                      style={{
                        borderColor: `${resultVisual?.hex}55`,
                        color: resultVisual?.hex,
                      }}
                    >
                      {resultVisual?.label}
                    </span>
                    <span className="rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 text-slate-400">
                      {result.switching_latency_ms.toLocaleString("id-ID")} ms
                    </span>
                    <span
                      className="rounded-full border px-2.5 py-1"
                      style={{
                        borderColor: accepted ? "#34d39955" : "#fb718555",
                        color: accepted ? "#6ee7b7" : "#fda4af",
                      }}
                    >
                      {accepted ? "DITERIMA" : "DITOLAK"}
                    </span>
                  </div>
                </div>

                <div className="relative mt-4 rounded-xl border border-white/[0.08] bg-black/30 p-4">
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-3 h-8 w-0.5 rounded-r"
                    style={{ background: resultVisual?.hex }}
                  />
                  <p className="max-h-72 overflow-y-auto whitespace-pre-wrap pr-2 text-sm leading-relaxed text-slate-200">
                    {result.answer}
                  </p>
                </div>

                {!accepted && recommendation ? (
                  <p className="mt-3 rounded-lg border border-rose-400/20 bg-rose-400/[0.05] px-3 py-2 text-xs text-rose-200/80">
                    Kamu menolak perpindahan — konteks tetap dipakai, modalitas
                    kembali ke {fromVisual?.label}.
                  </p>
                ) : null}

                <div className="mt-3 space-y-3">
                  {mediaSrc(result.media.audio_url) ? (
                    <AudioPlayer
                      key={mediaSrc(result.media.audio_url)}
                      src={mediaSrc(result.media.audio_url) as string}
                      transcript={result.answer}
                    />
                  ) : null}
                  {mediaSrc(result.media.video_url) ? (
                    <video
                      className="max-h-80 w-full rounded-xl border border-white/10 bg-black"
                      controls
                      src={mediaSrc(result.media.video_url)}
                    >
                      <track
                        kind="captions"
                        label="Transkrip"
                        src={`data:text/vtt,${encodeURIComponent(
                          `WEBVTT\n\n00:00:00.000 --> 00:10:00.000\n${result.answer.replaceAll("\n", " ")}`
                        )}`}
                        srcLang="id"
                      />
                    </video>
                  ) : null}
                  {result.media.voice_error || result.media.note ? (
                    <p className="font-mono text-[10px] tracking-wide text-slate-500">
                      {result.media.voice_error ?? result.media.note}
                    </p>
                  ) : null}
                </div>

                <motion.button
                  className="mt-4 inline-flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-4 py-2.5 font-mono text-[10px] tracking-widest text-slate-300 uppercase transition hover:border-cyan-300/40 hover:text-cyan-200 focus-visible:outline-2 focus-visible:outline-cyan-300"
                  onClick={reset}
                  type="button"
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                >
                  <RotateCcw className="size-3.5" />
                  Sinyal baru
                </motion.button>
              </div>

              <div className="space-y-3">
                <p className="font-mono text-[9px] tracking-[0.24em] text-slate-500 uppercase">
                  Context payload
                </p>
                <pre className="max-h-64 overflow-auto rounded-xl border border-white/[0.07] bg-black/35 p-3 font-mono text-[10px] leading-relaxed whitespace-pre-wrap text-slate-500">
                  {result.context_summary}
                </pre>
                <div className="rounded-xl border border-white/[0.07] bg-black/25 p-3">
                  <p className="font-mono text-[9px] tracking-widest text-slate-600 uppercase">
                    Evaluation log
                  </p>
                  <dl className="mt-2 space-y-1.5 font-mono text-[10px]">
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-600">decision</dt>
                      <dd className="text-slate-300">{result.decision}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-600">latency</dt>
                      <dd className="text-cyan-300 tabular-nums">
                        {result.switching_latency_ms} ms
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-600">from → to</dt>
                      <dd className="text-slate-300">
                        {recommendation?.from_modality} →{" "}
                        {result.active_modality}
                      </dd>
                    </div>
                  </dl>
                </div>
              </div>
            </motion.section>
          ) : recommendation ? (
            <motion.section
              animate={{ opacity: 1, y: 0 }}
              className="mt-5 grid gap-5 rounded-2xl border border-cyan-300/20 bg-[#080d18]/90 p-5 shadow-[0_0_60px_rgba(34,211,238,0.06)] backdrop-blur-xl lg:grid-cols-[minmax(0,1fr)_300px]"
              exit={{ opacity: 0, y: -10 }}
              initial={{ opacity: 0, y: 18 }}
              key="decision"
              transition={{ duration: 0.35 }}
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[10px] tracking-widest text-amber-300/80">
                    03
                  </span>
                  <h2 className="font-mono text-xs font-semibold tracking-[0.18em] text-white uppercase">
                    Persetujuan manusia · HITL
                  </h2>
                </div>
                <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300">
                  {reason}
                </p>
                {intentMeta && situationMeta ? (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 font-mono text-[9px] tracking-wider text-slate-400 uppercase">
                      {IntentIcon ? (
                        <IntentIcon className="size-3 text-cyan-300" />
                      ) : null}
                      intent: {intentMeta.label}
                    </span>
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 font-mono text-[9px] tracking-wider text-slate-400 uppercase">
                      {SituationIcon ? (
                        <SituationIcon className="size-3 text-violet-300" />
                      ) : null}
                      situasi: {situationMeta.label}
                    </span>
                  </div>
                ) : null}
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {recommendation.detected_context.signals.map((signal) => (
                    <span
                      className="rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 font-mono text-[9px] tracking-wide text-slate-500"
                      key={signal}
                    >
                      {signal}
                    </span>
                  ))}
                </div>
                <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {Object.entries(recommendation.scores ?? {}).map(
                    ([id, score]) => {
                      const visual = visualFor(id);
                      const Icon = visual.icon;
                      return (
                        <div
                          className="rounded-lg border border-white/[0.07] bg-black/25 px-3 py-2"
                          key={id}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="flex items-center gap-1.5 font-mono text-[9px] tracking-wider text-slate-500 uppercase">
                              <Icon
                                className="size-3"
                                style={{ color: visual.hex }}
                              />
                              {visual.label}
                            </span>
                            <span className="font-mono text-[10px] text-slate-300 tabular-nums">
                              {score.toFixed(2)}
                            </span>
                          </div>
                          <div className="mt-2 h-1 overflow-hidden rounded-full bg-white/10">
                            <motion.div
                              animate={{
                                width: `${Math.max(3, (score / maxScore) * 100)}%`,
                              }}
                              className="h-full rounded-full"
                              initial={{ width: 0 }}
                              style={{
                                background: visual.hex,
                                boxShadow: `0 0 8px ${visual.hex}`,
                              }}
                              transition={{ duration: 0.7, ease: "easeOut" }}
                            />
                          </div>
                        </div>
                      );
                    }
                  )}
                </div>
              </div>

              <div className="rounded-xl border border-white/10 bg-black/30 p-4">
                <div className="flex items-center gap-2 text-amber-200">
                  <ShieldCheck className="size-4" />
                  <p className="font-mono text-[10px] font-semibold tracking-[0.16em] uppercase">
                    Eksekusi manual
                  </p>
                </div>
                <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
                  Engine hanya merekomendasikan. Tidak ada perpindahan modalitas
                  sebelum kamu menekan tombol di bawah.
                </p>
                <div className="mt-4 space-y-2">
                  <motion.button
                    className="flex w-full items-center justify-center gap-2 rounded-lg border px-3 py-3 font-mono text-[10px] font-semibold tracking-[0.14em] uppercase focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-40"
                    disabled={busy}
                    onClick={accept}
                    style={{
                      background: `${toVisual?.hex}1a`,
                      borderColor: `${toVisual?.hex}99`,
                      color: toVisual?.hex,
                      outlineColor: toVisual?.hex,
                    }}
                    type="button"
                    whileHover={busy ? undefined : { scale: 1.02 }}
                    whileTap={busy ? undefined : { scale: 0.98 }}
                  >
                    {busy ? (
                      <Loader2 className="size-3.5 animate-spin" />
                    ) : (
                      <ThumbsUp className="size-3.5" />
                    )}
                    {recommendation.modality_switch_detected
                      ? `Pindah ke ${toVisual?.label}`
                      : `Lanjut di ${toVisual?.label}`}
                  </motion.button>
                  <motion.button
                    className="flex w-full items-center justify-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-3 py-3 font-mono text-[10px] tracking-[0.14em] text-slate-400 uppercase transition hover:border-white/20 hover:text-slate-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-300 disabled:cursor-not-allowed disabled:opacity-40"
                    disabled={busy}
                    onClick={reject}
                    type="button"
                    whileHover={busy ? undefined : { scale: 1.02 }}
                    whileTap={busy ? undefined : { scale: 0.98 }}
                  >
                    <ThumbsDown className="size-3.5" />
                    {recommendation.modality_switch_detected
                      ? `Tetap di ${fromVisual?.label}`
                      : "Tolak rekomendasi"}
                  </motion.button>
                </div>
              </div>
            </motion.section>
          ) : null}
        </AnimatePresence>

        <footer className="mt-8 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.06] pt-4 font-mono text-[9px] tracking-wider text-slate-600 uppercase">
          <span>Prototipe tahap 4 · rule engine + konfirmasi manusia</span>
          <span>evaluation_log · text / voice / avatar</span>
        </footer>
      </div>
    </div>
  );
}

function EngineStatus({
  health,
  offline,
}: {
  health: HealthData | null;
  offline: boolean;
}) {
  if (offline) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-400/30 bg-rose-500/10 px-3 py-1.5 text-rose-300">
        <span className="size-1.5 rounded-full bg-rose-400" />
        Backend offline
      </span>
    );
  }
  if (!health) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-slate-400">
        <Loader2 className="size-3 animate-spin" />
        Connecting
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-300/20 bg-emerald-400/5 px-3 py-1.5 text-emerald-300/90">
      <span className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
      {health.llm_model ?? health.llm_provider ?? "engine"}
    </span>
  );
}
