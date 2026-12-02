import { disiaiUrl } from "@/lib/disiai/config";

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const response = await fetch(disiaiUrl("/switch/confirm"), {
      body: JSON.stringify(body),
      headers: { "Content-Type": "application/json" },
      method: "POST",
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
