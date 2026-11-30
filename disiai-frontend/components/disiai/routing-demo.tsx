"use client";

import { useCallback, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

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
  requires_user_confirmation: boolean;
};

type NetworkInformation = {
  effectiveType?: string;
  downlink?: number;
  rtt?: number;
  saveData?: boolean;
};

function detectBandwidth(): string {
  if (typeof navigator === "undefined") return "unknown";
  const nav = navigator as Navigator & {
    connection?: NetworkInformation;
    mozConnection?: NetworkInformation;
    webkitConnection?: NetworkInformation;
  };
  const connection =
    nav.connection ?? nav.mozConnection ?? nav.webkitConnection;
  if (!connection) return "unknown";

  if (connection.saveData) return "low";
  const effectiveType = connection.effectiveType?.toLowerCase();
  if (effectiveType === "slow-2g" || effectiveType === "2g") return "low";
  if (effectiveType === "3g") return "medium";
  if (effectiveType === "4g" || effectiveType === "5g") return "high";
  return "unknown";
}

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

const modalityLabel: Record<string, string> = {
  avatar: "Avatar",
  text: "Text",
  voice: "Voice",
};

export function RoutingDemo() {
  const conversationId = useRef<string | null>(null);
  const [text, setText] = useState("");
  const [recommendation, setRecommendation] =
    useState<RecommendationData | null>(null);
  const [result, setResult] = useState<ConfirmData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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
        conversation_id: getConversationId(),
        input_modality: "text",
        text,
        bandwidth: detectBandwidth(),
      });
      setRecommendation(data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Analisis gagal");
    } finally {
      setBusy(false);
    }
  }, [getConversationId, text]);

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

  const handleTextChange = useCallback(
    (event: React.ChangeEvent<HTMLTextAreaElement>) => {
      setText(event.target.value);
    },
    []
  );

  const accept = useCallback(() => decide("accept"), [decide]);
  const reject = useCallback(() => decide("reject"), [decide]);

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 p-6">
      <div className="space-y-2">
        <h1 className="font-semibold text-2xl">DISIAI Routing Demo</h1>
        <p className="text-muted-foreground text-sm">
          Ekstraksi konteks implisit → rekomendasi modalitas → konfirmasi
          manusia. Perpindahan modalitas tidak pernah dilakukan otomatis.
        </p>
      </div>

      <div className="space-y-3">
        <Textarea
          onChange={handleTextChange}
          placeholder="Contoh: Sibuk menyetir, segera jawab singkat"
          rows={4}
          value={text}
        />
        <Button disabled={busy || !text.trim()} onClick={analyze}>
          {busy ? "Memproses..." : "Analisis konteks"}
        </Button>
      </div>

      {error ? <p className="text-destructive text-sm">{error}</p> : null}

      {recommendation ? (
        <div className="space-y-4 rounded-xl border p-4">
          <div className="space-y-1">
            <h2 className="font-medium">Konteks terdeteksi</h2>
            <p className="text-sm">
              intent={recommendation.detected_context.intent} · urgency=
              {recommendation.detected_context.urgency} · situation=
              {recommendation.detected_context.situation} · bandwidth=
              {recommendation.detected_context.bandwidth} · preferensi=
              {recommendation.detected_context.historical_preference ?? "baru"}
            </p>
            <p className="text-sm font-medium">
              {recommendation.modality_switch_detected
                ? `Perpindahan terdeteksi: ${modalityLabel[recommendation.from_modality] ?? recommendation.from_modality} → ${modalityLabel[recommendation.to_modality] ?? recommendation.to_modality}`
                : `Tidak ada perpindahan (tetap ${modalityLabel[recommendation.current_modality] ?? recommendation.current_modality})`}
            </p>
            <p className="text-muted-foreground text-xs">
              {recommendation.detected_context.signals.join(", ")}
            </p>
          </div>

          <div className="space-y-2 rounded-lg bg-muted/40 p-4">
            <p className="font-medium">
              Rekomendasi:{" "}
              {modalityLabel[recommendation.recommended_modality] ??
                recommendation.recommended_modality}{" "}
              ({Math.round(recommendation.confidence * 100)}%)
            </p>
            <p className="text-sm">{recommendation.reason}</p>
            <div className="flex gap-2 pt-2">
              <Button disabled={busy} onClick={accept}>
                Terima
              </Button>
              <Button disabled={busy} onClick={reject} variant="outline">
                Tolak
              </Button>
            </div>
          </div>
        </div>
      ) : null}

      {result ? (
        <div className="space-y-3 rounded-xl border p-4">
          <p className="font-medium">
            Modalitas aktif:{" "}
            {modalityLabel[result.active_modality] ?? result.active_modality}
            {" · "}latensi {result.switching_latency_ms} ms
          </p>
          <p className="text-sm">{result.answer}</p>
          {mediaSrc(result.media.audio_url) ? (
            <audio controls src={mediaSrc(result.media.audio_url)}>
              <track
                kind="captions"
                label="Transkrip"
                src={`data:text/vtt,${encodeURIComponent(`WEBVTT\n\n00:00:00.000 --> 00:10:00.000\n${result.answer.replaceAll("\n", " ")}`)}`}
                srcLang="id"
              />
            </audio>
          ) : null}
          {mediaSrc(result.media.video_url) ? (
            <video
              className="max-h-80 w-full rounded-lg"
              controls
              src={mediaSrc(result.media.video_url)}
            >
              <track
                kind="captions"
                label="Transkrip"
                src={`data:text/vtt,${encodeURIComponent(`WEBVTT\n\n00:00:00.000 --> 00:10:00.000\n${result.answer.replaceAll("\n", " ")}`)}`}
                srcLang="id"
              />
            </video>
          ) : null}
          {result.media.voice_error || result.media.note ? (
            <p className="text-muted-foreground text-xs">
              {result.media.voice_error ?? result.media.note}
            </p>
          ) : null}
          <details className="text-sm">
            <summary className="cursor-pointer">
              Konteks yang diteruskan ke modalitas tujuan
            </summary>
            <pre className="mt-2 whitespace-pre-wrap text-xs">
              {result.context_summary}
            </pre>
          </details>
        </div>
      ) : null}
    </div>
  );
}
