"use client";

import { AnimatePresence, motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import {
  AlertCircle,
  ArrowRight,
  Check,
  CheckCircle2,
  Code2,
  Eye,
  Gauge,
  HelpCircle,
  Loader2,
  Lock,
  Mic,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Timer,
  Type,
  Users,
  Video,
  Volume2,
  Wifi,
  Zap,
} from "lucide-react";
import type { ChangeEvent, KeyboardEvent, MouseEvent } from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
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

type ModalityMeta = {
  label: string;
  icon: LucideIcon;
  tagline: string;
  accent: string;
  soft: string;
  bar: string;
};

const MODALITY_META: Record<ModalityId, ModalityMeta> = {
  avatar: {
    accent: "text-emerald-600 dark:text-emerald-400",
    bar: "bg-emerald-500",
    icon: Video,
    label: "Avatar",
    soft: "border-emerald-500/20 bg-emerald-500/10",
    tagline: "Tatap muka virtual",
  },
  text: {
    accent: "text-sky-600 dark:text-sky-400",
    bar: "bg-sky-500",
    icon: Type,
    label: "Text",
    soft: "border-sky-500/20 bg-sky-500/10",
    tagline: "Terstruktur & analitis",
  },
  voice: {
    accent: "text-violet-600 dark:text-violet-400",
    bar: "bg-violet-500",
    icon: Mic,
    label: "Voice",
    soft: "border-violet-500/20 bg-violet-500/10",
    tagline: "Cepat & hands-free",
  },
};

const MODALITIES: ModalityId[] = ["text", "voice", "avatar"];

const EXAMPLES: { icon: LucideIcon; label: string; text: string }[] = [
  {
    icon: Mic,
    label: "Sibuk menyetir",
    text: "Sibuk menyetir, segera jawab singkat",
  },
  {
    icon: Code2,
    label: "Analisis kode",
    text: "Tolong analisis kode Python ini dan jelaskan error-nya",
  },
  {
    icon: Eye,
    label: "Di ruang publik",
    text: "Saya sedang di depan banyak orang, jangan tampilkan suara",
  },
  {
    icon: Users,
    label: "Latihan wawancara",
    text: "Simulasi wawancara kerja, saya ingin latihan",
  },
];

const INTENT_META: Record<string, { label: string; icon: LucideIcon }> = {
  interpersonal: { icon: Users, label: "Interpersonal" },
  quick_question: { icon: HelpCircle, label: "Pertanyaan singkat" },
  technical: { icon: Code2, label: "Teknis / analitis" },
};

const URGENCY_META: Record<string, { label: string; className: string }> = {
  high: { className: "text-rose-600 dark:text-rose-400", label: "Tinggi" },
  low: {
    className: "text-emerald-600 dark:text-emerald-400",
    label: "Rendah",
  },
  medium: { className: "text-amber-600 dark:text-amber-400", label: "Sedang" },
};

const SITUATION_META: Record<string, { label: string; icon: LucideIcon }> = {
  hands_free: { icon: Volume2, label: "Hands-free" },
  private: { icon: Lock, label: "Privat" },
  public: { icon: Eye, label: "Ruang publik" },
};

const BANDWIDTH_META: Record<string, { label: string; className: string }> = {
  high: {
    className: "text-emerald-600 dark:text-emerald-400",
    label: "Tinggi",
  },
  low: { className: "text-rose-600 dark:text-rose-400", label: "Rendah" },
  medium: { className: "text-amber-600 dark:text-amber-400", label: "Sedang" },
  unknown: { className: "text-muted-foreground", label: "Tidak diketahui" },
};

function metaFor(id: string): ModalityMeta {
  const meta = MODALITY_META[id as ModalityId];
  if (meta) {
    return meta;
  }
  return {
    accent: "text-muted-foreground",
    bar: "bg-muted-foreground",
    icon: Sparkles,
    label: id,
    soft: "border-border bg-muted",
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
    const value = Number(event.target.value);
    audio.currentTime = value;
    setProgress(value);
  }, []);

  return (
    <div className="rounded-xl border bg-background/70 p-3">
      <div className="flex items-center gap-3">
        <button
          aria-label={playing ? "Jeda audio" : "Putar audio"}
          className="grid size-10 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground transition hover:opacity-90"
          onClick={toggle}
          type="button"
        >
          {playing ? (
            <Pause className="size-4" />
          ) : (
            <Play className="ml-0.5 size-4" />
          )}
        </button>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5 text-xs font-medium">
            <Volume2 className="size-3.5" />
            Audio jawaban
          </div>
          <input
            aria-label="Posisi audio"
            className="mt-1.5 h-1 w-full cursor-pointer accent-primary"
            max={duration || 0}
            min={0}
            onChange={seek}
            step={0.1}
            type="range"
            value={progress}
          />
          <div className="mt-1 flex justify-between text-[10px] text-muted-foreground tabular-nums">
            <span>{formatTime(progress)}</span>
            <span>{formatTime(duration)}</span>
          </div>
        </div>
      </div>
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

function StepRail({
  active,
  completed,
}: {
  active: number;
  completed: number;
}) {
  const steps = [
    { icon: Sparkles, id: 1, label: "Analisis" },
    { icon: Gauge, id: 2, label: "Rekomendasi" },
    { icon: ShieldCheck, id: 3, label: "Konfirmasi" },
    { icon: CheckCircle2, id: 4, label: "Hasil" },
  ];

  return (
    <ol className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {steps.map((step) => {
        const done = step.id <= completed;
        const current = step.id === active && !done;
        return (
          <li key={step.id}>
            <div
              className={cn(
                "flex items-center gap-2 rounded-xl border px-3 py-2 transition-colors",
                done && "border-emerald-500/30 bg-emerald-500/5",
                current && "border-primary/40 bg-primary/5",
                !(done || current) && "border-border/60 bg-card/40"
              )}
            >
              <span
                className={cn(
                  "grid size-6 shrink-0 place-items-center rounded-full text-[11px] font-semibold",
                  done && "bg-emerald-500 text-white",
                  current && "bg-primary text-primary-foreground",
                  !(done || current) && "bg-muted text-muted-foreground"
                )}
              >
                {done ? <Check className="size-3.5" /> : step.id}
              </span>
              <span
                className={cn(
                  "truncate text-xs font-medium",
                  !(done || current) && "text-muted-foreground"
                )}
              >
                {step.label}
              </span>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function ConfidenceRing({ value }: { value: number }) {
  const clamped = Math.min(1, Math.max(0, value));
  const pct = Math.round(clamped * 100);
  const radius = 26;
  const circumference = 2 * Math.PI * radius;

  return (
    <div className="relative grid size-20 shrink-0 place-items-center">
      <svg className="size-20 -rotate-90" viewBox="0 0 64 64">
        <circle
          className="text-muted"
          cx="32"
          cy="32"
          fill="none"
          r={radius}
          stroke="currentColor"
          strokeWidth="5"
        />
        <circle
          className="text-primary transition-[stroke-dashoffset] duration-700 ease-out"
          cx="32"
          cy="32"
          fill="none"
          r={radius}
          stroke="currentColor"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - clamped)}
          strokeLinecap="round"
          strokeWidth="5"
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center">
        <span className="text-sm font-semibold tabular-nums">{pct}%</span>
      </div>
    </div>
  );
}

function ModalityPill({
  id,
  side,
  highlight,
}: {
  id: string;
  side: "from" | "to";
  highlight?: boolean;
}) {
  const meta = metaFor(id);
  const Icon = meta.icon;

  return (
    <div
      className={cn(
        "flex min-w-0 flex-1 flex-col gap-1.5 rounded-xl border p-3 transition-all",
        highlight ? "border-primary/40 bg-primary/5 shadow-sm" : "bg-card"
      )}
    >
      <div className="flex items-center gap-2">
        <span
          className={cn(
            "grid size-8 shrink-0 place-items-center rounded-lg border",
            meta.soft
          )}
        >
          <Icon className={cn("size-4", meta.accent)} />
        </span>
        <div className="min-w-0">
          <p className="text-[10px] text-muted-foreground uppercase tracking-wider">
            {side === "from" ? "Dari" : "Ke"}
          </p>
          <p className="truncate text-sm font-semibold">{meta.label}</p>
        </div>
      </div>
      <p className="truncate text-[11px] text-muted-foreground">
        {meta.tagline}
      </p>
    </div>
  );
}

function ContextItem({
  icon: Icon,
  label,
  value,
  valueClassName,
}: {
  icon: LucideIcon;
  label: string;
  value: string;
  valueClassName?: string;
}) {
  return (
    <div className="rounded-xl border bg-background/60 p-3">
      <div className="flex items-center gap-1.5 text-[10px] font-medium text-muted-foreground uppercase tracking-wider">
        <Icon className="size-3" />
        {label}
      </div>
      <p className={cn("mt-1 truncate text-sm font-medium", valueClassName)}>
        {value}
      </p>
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
    try {
      const data = await postJson<RecommendationData>("/api/disiai/recommend", {
        bandwidth,
        conversation_id: getConversationId(),
        input_modality: inputModality,
        text,
      });
      setRecommendation(data);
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
    conversationId.current = null;
  }, []);

  const applyExample = useCallback((example: string) => {
    setText(example);
    setRecommendation(null);
    setResult(null);
    setError(null);
  }, []);

  const changeModality = useCallback((modality: ModalityId) => {
    setInputModality(modality);
    setRecommendation(null);
    setResult(null);
  }, []);

  const handleModalityClick = useCallback(
    (event: MouseEvent<HTMLButtonElement>) => {
      const modality = event.currentTarget.dataset.modality as
        | ModalityId
        | undefined;
      if (modality) {
        changeModality(modality);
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

  const activeStep = result ? 4 : recommendation ? 3 : 1;
  const completedSteps = result ? 4 : recommendation ? 2 : 0;
  const bandwidthMeta = BANDWIDTH_META[bandwidth] ?? BANDWIDTH_META.unknown;

  const recommendationReason = recommendation
    ? (recommendation.reason.split("Skor:")[0] ?? recommendation.reason).trim()
    : "";
  const toMeta = recommendation ? metaFor(recommendation.to_modality) : null;
  const fromMeta = recommendation
    ? metaFor(recommendation.from_modality)
    : null;
  const resultMeta = result ? metaFor(result.active_modality) : null;
  const ResultIcon = resultMeta?.icon;
  const resultAccepted = result?.decision === "accept";

  return (
    <div className="relative min-h-dvh overflow-hidden bg-background">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(60% 45% at 50% 0%, color-mix(in oklch, var(--color-primary) 10%, transparent), transparent 70%)",
        }}
      />

      <div className="relative mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 lg:py-12">
        <header className="flex flex-col gap-5 border-border/60 border-b pb-7">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="inline-flex items-center gap-2 rounded-full border bg-card/60 px-3 py-1 text-xs font-medium backdrop-blur-sm">
              <Sparkles className="size-3.5 text-primary" />
              DISIAI · Adaptive Modality Router
            </div>
            <EngineStatus health={health} offline={healthError} />
          </div>
          <div className="max-w-3xl space-y-3">
            <h1 className="text-balance font-semibold text-3xl tracking-tight sm:text-4xl">
              Satu percakapan,{" "}
              <span className="text-muted-foreground">tiga modalitas.</span>
            </h1>
            <p className="text-muted-foreground text-sm leading-relaxed sm:text-base">
              Engine membaca konteks implisit — urgensi, situasi, bandwidth, dan
              preferensi — lalu merekomendasikan Text, Voice, atau Avatar. Tidak
              ada perpindahan tanpa persetujuanmu.
            </p>
          </div>
        </header>

        <StepRail active={activeStep} completed={completedSteps} />

        <AnimatePresence>
          {error ? (
            <motion.div
              animate={{ opacity: 1, y: 0 }}
              className="flex items-start gap-2 rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-destructive text-sm"
              exit={{ opacity: 0, y: -4 }}
              initial={{ opacity: 0, y: -4 }}
            >
              <AlertCircle className="mt-0.5 size-4 shrink-0" />
              <span>{error}</span>
            </motion.div>
          ) : null}
        </AnimatePresence>

        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
          <div className="space-y-6">
            <motion.section
              animate={{ opacity: 1, y: 0 }}
              className="rounded-2xl border border-border/70 bg-card/70 p-5 shadow-sm backdrop-blur-sm"
              initial={{ opacity: 0, y: 12 }}
              transition={{ duration: 0.3 }}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm font-medium">
                  <span className="grid size-6 place-items-center rounded-full bg-primary text-[11px] text-primary-foreground">
                    1
                  </span>
                  Tulis pesan
                </div>
                <div className="inline-flex items-center gap-1.5 rounded-full border bg-background/70 px-2.5 py-1 text-[11px]">
                  <Wifi className="size-3 text-muted-foreground" />
                  <span className="text-muted-foreground">Bandwidth</span>
                  <span className={cn("font-medium", bandwidthMeta.className)}>
                    {bandwidthMeta.label}
                  </span>
                </div>
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2">
                {MODALITIES.map((modality) => {
                  const meta = MODALITY_META[modality];
                  const Icon = meta.icon;
                  const selected = inputModality === modality;
                  return (
                    <button
                      aria-pressed={selected}
                      className={cn(
                        "group flex flex-col items-start gap-2 rounded-xl border p-3 text-left transition-all",
                        selected
                          ? "border-primary/40 bg-primary/5 shadow-sm"
                          : "border-border/70 bg-background/40 hover:border-border hover:bg-muted/40"
                      )}
                      data-modality={modality}
                      key={modality}
                      onClick={handleModalityClick}
                      type="button"
                    >
                      <span
                        className={cn(
                          "grid size-8 place-items-center rounded-lg border transition-colors",
                          meta.soft
                        )}
                      >
                        <Icon className={cn("size-4", meta.accent)} />
                      </span>
                      <span className="w-full">
                        <span className="block text-sm font-medium">
                          {meta.label}
                        </span>
                        <span className="block truncate text-[11px] text-muted-foreground">
                          {meta.tagline}
                        </span>
                      </span>
                    </button>
                  );
                })}
              </div>

              <div className="relative mt-3">
                <Textarea
                  className="min-h-28 resize-none rounded-xl bg-background/60 pr-3 text-sm"
                  onChange={handleTextChange}
                  onKeyDown={handleKeyDown}
                  placeholder="Contoh: Sibuk menyetir, segera jawab singkat"
                  rows={4}
                  value={text}
                />
              </div>

              <div className="mt-2 flex items-center justify-between text-[11px] text-muted-foreground">
                <span>
                  {text.length} karakter · Ctrl/⌘ + Enter untuk analisis
                </span>
                {text || recommendation || result ? (
                  <button
                    className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 transition-colors hover:bg-muted hover:text-foreground"
                    onClick={reset}
                    type="button"
                  >
                    <RotateCcw className="size-3" />
                    Reset
                  </button>
                ) : null}
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {EXAMPLES.map((example) => {
                  const Icon = example.icon;
                  return (
                    <button
                      className="inline-flex items-center gap-1.5 rounded-full border border-border/70 bg-background/50 px-2.5 py-1 text-[11px] text-muted-foreground transition-colors hover:border-border hover:bg-muted hover:text-foreground"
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

              <Button
                className="mt-4 w-full"
                disabled={busy || !text.trim()}
                onClick={analyze}
                size="lg"
              >
                {busy && !recommendation ? (
                  <>
                    <Loader2 className="animate-spin" />
                    Menganalisis konteks...
                  </>
                ) : (
                  <>
                    <Sparkles />
                    Analisis & rekomendasikan
                  </>
                )}
              </Button>
            </motion.section>

            <AnimatePresence mode="wait">
              {result ? (
                <motion.section
                  animate={{ opacity: 1, y: 0 }}
                  className="space-y-4 rounded-2xl border border-border/70 bg-card/70 p-5 shadow-sm backdrop-blur-sm"
                  exit={{ opacity: 0, y: -8 }}
                  initial={{ opacity: 0, y: 16 }}
                  key="result"
                  transition={{ duration: 0.3 }}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="grid size-6 place-items-center rounded-full bg-emerald-500 text-white">
                        <Check className="size-3.5" />
                      </span>
                      <h2 className="font-semibold text-base">Hasil</h2>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant={resultAccepted ? "secondary" : "outline"}>
                        {resultAccepted ? "Diterima" : "Ditolak"}
                      </Badge>
                      <Badge variant="outline">
                        <Timer />
                        {result.switching_latency_ms.toLocaleString("id-ID")} ms
                      </Badge>
                      {ResultIcon && resultMeta ? (
                        <Badge variant="outline">
                          <ResultIcon
                            className={cn("size-3", resultMeta.accent)}
                          />
                          {resultMeta.label}
                        </Badge>
                      ) : null}
                    </div>
                  </div>

                  {!resultAccepted && recommendation ? (
                    <p className="rounded-lg bg-muted/50 px-3 py-2 text-muted-foreground text-xs">
                      Kamu menolak perpindahan. Percakapan tetap berjalan di{" "}
                      <span className="font-medium text-foreground">
                        {fromMeta?.label ?? recommendation.from_modality}
                      </span>
                      .
                    </p>
                  ) : null}

                  <div className="max-h-[28rem] overflow-y-auto whitespace-pre-wrap rounded-xl border bg-muted/30 p-4 text-sm leading-relaxed">
                    {result.answer}
                  </div>

                  {mediaSrc(result.media.audio_url) ? (
                    <AudioPlayer
                      key={mediaSrc(result.media.audio_url)}
                      src={mediaSrc(result.media.audio_url) as string}
                      transcript={result.answer}
                    />
                  ) : null}

                  {mediaSrc(result.media.video_url) ? (
                    <video
                      className="max-h-80 w-full rounded-xl border bg-black"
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
                    <p className="text-muted-foreground text-xs">
                      {result.media.voice_error ?? result.media.note}
                    </p>
                  ) : null}

                  <details className="group rounded-xl border bg-background/50">
                    <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2.5 text-sm font-medium">
                      Konteks yang diteruskan
                      <span className="text-muted-foreground text-xs transition-transform group-open:rotate-180">
                        ▾
                      </span>
                    </summary>
                    <pre className="max-h-48 overflow-auto whitespace-pre-wrap border-border/60 border-t px-3 py-2.5 text-muted-foreground text-xs">
                      {result.context_summary}
                    </pre>
                  </details>

                  <Button className="w-full" onClick={reset} variant="outline">
                    <RotateCcw />
                    Analisis pesan lain
                  </Button>
                </motion.section>
              ) : null}
            </AnimatePresence>
          </div>

          <div className="lg:sticky lg:top-6">
            <AnimatePresence mode="wait">
              {busy && !recommendation ? (
                <motion.div
                  animate={{ opacity: 1 }}
                  className="space-y-4 rounded-2xl border border-border/70 bg-card/50 p-5"
                  exit={{ opacity: 0 }}
                  initial={{ opacity: 0 }}
                  key="loading"
                >
                  <div className="flex items-center justify-between">
                    <div className="h-4 w-32 animate-pulse rounded bg-muted" />
                    <div className="size-16 animate-pulse rounded-full bg-muted" />
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="h-20 flex-1 animate-pulse rounded-xl bg-muted" />
                    <div className="size-8 animate-pulse rounded-full bg-muted" />
                    <div className="h-20 flex-1 animate-pulse rounded-xl bg-muted" />
                  </div>
                  <div className="h-4 w-3/4 animate-pulse rounded bg-muted" />
                  <div className="grid grid-cols-2 gap-2">
                    {[0, 1, 2, 3].map((item) => (
                      <div
                        className="h-16 animate-pulse rounded-xl bg-muted"
                        key={item}
                      />
                    ))}
                  </div>
                  <p className="flex items-center gap-2 text-muted-foreground text-xs">
                    <Loader2 className="size-3.5 animate-spin" />
                    Engine sedang membaca konteks...
                  </p>
                </motion.div>
              ) : recommendation ? (
                <motion.section
                  animate={{ opacity: 1, y: 0 }}
                  className="space-y-5 rounded-2xl border border-border/70 bg-card/80 p-5 shadow-lg backdrop-blur-sm"
                  exit={{ opacity: 0, y: -8 }}
                  initial={{ opacity: 0, y: 16 }}
                  key="recommendation"
                  transition={{ duration: 0.3 }}
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 text-[10px] font-medium text-muted-foreground uppercase tracking-widest">
                        <Gauge className="size-3" />
                        Rekomendasi engine
                      </div>
                      <h2 className="mt-1 truncate font-semibold text-xl">
                        {toMeta?.label}
                      </h2>
                      <p className="mt-0.5 text-muted-foreground text-xs">
                        Keyakinan engine terhadap pilihan ini
                      </p>
                    </div>
                    <ConfidenceRing value={recommendation.confidence} />
                  </div>

                  <div className="flex items-center gap-2">
                    <ModalityPill
                      id={recommendation.from_modality}
                      side="from"
                    />
                    <div className="flex shrink-0 flex-col items-center gap-1 px-0.5">
                      {recommendation.modality_switch_detected ? (
                        <>
                          <motion.span
                            animate={{ x: [0, 4, 0] }}
                            className="grid size-8 place-items-center rounded-full border bg-background shadow-sm"
                            transition={{
                              duration: 1.4,
                              ease: "easeInOut",
                              repeat: Number.POSITIVE_INFINITY,
                            }}
                          >
                            <ArrowRight className="size-4" />
                          </motion.span>
                          <span className="font-medium text-[10px] text-muted-foreground">
                            switch
                          </span>
                        </>
                      ) : (
                        <span className="rounded-full border bg-background px-2 py-1 text-[10px] text-muted-foreground">
                          tetap
                        </span>
                      )}
                    </div>
                    <ModalityPill
                      highlight={recommendation.modality_switch_detected}
                      id={recommendation.to_modality}
                      side="to"
                    />
                  </div>

                  <div className="rounded-xl border bg-muted/30 p-3">
                    <div className="flex gap-2">
                      <Sparkles className="mt-0.5 size-3.5 shrink-0 text-primary" />
                      <p className="text-muted-foreground text-xs leading-relaxed">
                        {recommendationReason}
                      </p>
                    </div>
                  </div>

                  {recommendation.scores ? (
                    <div className="space-y-2">
                      <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-widest">
                        Skor modalitas
                      </p>
                      {MODALITIES.map((modality) => {
                        const meta = MODALITY_META[modality];
                        const score = recommendation.scores?.[modality] ?? 0;
                        const maxScore = Math.max(
                          ...Object.values(recommendation.scores ?? { x: 0 }),
                          0.01
                        );
                        const width = Math.max(
                          2,
                          Math.round((score / maxScore) * 100)
                        );
                        return (
                          <div key={modality}>
                            <div className="flex items-center justify-between text-[11px]">
                              <span className="text-muted-foreground">
                                {meta.label}
                              </span>
                              <span className="font-medium tabular-nums">
                                {score.toFixed(2)}
                              </span>
                            </div>
                            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-muted">
                              <motion.div
                                animate={{ width: `${width}%` }}
                                className={cn("h-full rounded-full", meta.bar)}
                                initial={{ width: 0 }}
                                transition={{
                                  duration: 0.6,
                                  ease: "easeOut",
                                }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  ) : null}

                  <div>
                    <p className="mb-2 text-[10px] font-medium text-muted-foreground uppercase tracking-widest">
                      Konteks terdeteksi
                    </p>
                    <div className="grid grid-cols-2 gap-2">
                      <ContextItem
                        icon={
                          INTENT_META[recommendation.detected_context.intent]
                            ?.icon ?? Sparkles
                        }
                        label="Intent"
                        value={
                          INTENT_META[recommendation.detected_context.intent]
                            ?.label ?? recommendation.detected_context.intent
                        }
                      />
                      <ContextItem
                        icon={Zap}
                        label="Urgensi"
                        value={
                          URGENCY_META[recommendation.detected_context.urgency]
                            ?.label ?? recommendation.detected_context.urgency
                        }
                        valueClassName={
                          URGENCY_META[recommendation.detected_context.urgency]
                            ?.className
                        }
                      />
                      <ContextItem
                        icon={
                          SITUATION_META[
                            recommendation.detected_context.situation
                          ]?.icon ?? Eye
                        }
                        label="Situasi"
                        value={
                          SITUATION_META[
                            recommendation.detected_context.situation
                          ]?.label ?? recommendation.detected_context.situation
                        }
                      />
                      <ContextItem
                        icon={Wifi}
                        label="Bandwidth"
                        value={
                          BANDWIDTH_META[
                            recommendation.detected_context.bandwidth
                          ]?.label ?? recommendation.detected_context.bandwidth
                        }
                        valueClassName={
                          BANDWIDTH_META[
                            recommendation.detected_context.bandwidth
                          ]?.className
                        }
                      />
                    </div>
                    <div className="mt-2 flex items-center gap-2 rounded-xl border bg-background/60 px-3 py-2">
                      <span className="text-[10px] text-muted-foreground uppercase tracking-wider">
                        Preferensi
                      </span>
                      <span className="text-xs font-medium">
                        {recommendation.detected_context.historical_preference
                          ? metaFor(
                              recommendation.detected_context
                                .historical_preference
                            ).label
                          : "Belum ada"}
                      </span>
                    </div>
                  </div>

                  {recommendation.detected_context.signals.length > 0 ? (
                    <div className="flex flex-wrap gap-1.5">
                      {recommendation.detected_context.signals.map((signal) => (
                        <span
                          className="inline-flex items-center gap-1 rounded-full border bg-background/60 px-2 py-0.5 text-[10px] text-muted-foreground"
                          key={signal}
                        >
                          <span className="size-1 rounded-full bg-primary" />
                          {signal}
                        </span>
                      ))}
                    </div>
                  ) : null}

                  <div className="rounded-xl border border-primary/20 bg-primary/[0.04] p-4">
                    <div className="flex items-start gap-2.5">
                      <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary/10">
                        <ShieldCheck className="size-4 text-primary" />
                      </span>
                      <div>
                        <p className="text-sm font-medium">
                          Konfirmasi manusia (HITL)
                        </p>
                        <p className="mt-0.5 text-muted-foreground text-xs leading-relaxed">
                          Engine tidak akan memindahkan modalitas sebelum kamu
                          menyetujui.
                        </p>
                      </div>
                    </div>
                    <div className="mt-3 grid grid-cols-2 gap-2">
                      <Button disabled={busy} onClick={accept}>
                        {busy ? (
                          <Loader2 className="animate-spin" />
                        ) : (
                          <ThumbsUp />
                        )}
                        {recommendation.modality_switch_detected
                          ? `Pindah ke ${toMeta?.label}`
                          : "Terima"}
                      </Button>
                      <Button
                        disabled={busy}
                        onClick={reject}
                        variant="outline"
                      >
                        <ThumbsDown />
                        {recommendation.modality_switch_detected
                          ? `Tetap ${fromMeta?.label}`
                          : "Tolak"}
                      </Button>
                    </div>
                  </div>
                </motion.section>
              ) : (
                <motion.div
                  animate={{ opacity: 1 }}
                  className="flex min-h-[22rem] flex-col items-center justify-center gap-3 rounded-2xl border border-border/70 border-dashed bg-card/30 p-8 text-center"
                  exit={{ opacity: 0 }}
                  initial={{ opacity: 0 }}
                  key="empty"
                >
                  <span className="grid size-14 place-items-center rounded-2xl border bg-background/60">
                    <Sparkles className="size-6 text-muted-foreground" />
                  </span>
                  <div className="space-y-1">
                    <p className="font-medium text-sm">
                      Rekomendasi muncul di sini
                    </p>
                    <p className="mx-auto max-w-xs text-muted-foreground text-xs leading-relaxed">
                      Tulis pesan atau pilih contoh, lalu klik{" "}
                      <span className="font-medium text-foreground">
                        Analisis & rekomendasikan
                      </span>
                      . Engine akan menampilkan konteks, skor, dan alasan
                      pemilihan modalitas.
                    </p>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>

        <footer className="border-border/60 border-t pt-4 text-center text-[11px] text-muted-foreground">
          Prototipe Tahap 4 · decision engine deterministik + konfirmasi manusia
          · log tersimpan di{" "}
          <code className="rounded bg-muted px-1">evaluation_log</code>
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
      <div className="inline-flex items-center gap-1.5 rounded-full border border-destructive/30 bg-destructive/10 px-3 py-1 text-destructive text-xs">
        <span className="size-1.5 rounded-full bg-destructive" />
        Backend offline
      </div>
    );
  }

  if (!health) {
    return (
      <div className="inline-flex items-center gap-1.5 rounded-full border bg-card/60 px-3 py-1 text-muted-foreground text-xs">
        <Loader2 className="size-3 animate-spin" />
        Menghubungkan engine...
      </div>
    );
  }

  return (
    <div className="inline-flex flex-wrap items-center gap-1.5 rounded-full border bg-card/60 px-3 py-1 text-xs">
      <span className="size-1.5 rounded-full bg-emerald-500" />
      <span className="font-medium">{health.llm_provider ?? "engine"}</span>
      <span className="text-muted-foreground">·</span>
      <span className="text-muted-foreground">
        {health.llm_model ?? "model"}
      </span>
      <span className="text-muted-foreground">·</span>
      <span className="text-muted-foreground">
        {health.database_backend ?? "db"}
      </span>
    </div>
  );
}
