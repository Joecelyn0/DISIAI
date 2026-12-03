import { disiaiUrl } from "@/lib/disiai/config";

export async function GET() {
  try {
    const response = await fetch(disiaiUrl("/conversations"), {
      cache: "no-store",
    });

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
