import { disiaiUrl } from "@/lib/disiai/config";

type RouteContext = {
  params: Promise<{ conversationId: string }>;
};

export async function GET(_: Request, { params }: RouteContext) {
  const { conversationId } = await params;

  try {
    const response = await fetch(
      disiaiUrl(`/conversations/${encodeURIComponent(conversationId)}/messages`),
      { cache: "no-store" }
    );

    return new Response(await response.text(), {
      headers: { "Content-Type": "application/json" },
      status: response.status,
    });
  } catch {
    return Response.json(
      { error: "DISIAI backend tidak dapat dihubungi" },
      { status: 503 }
    );
  }
}
