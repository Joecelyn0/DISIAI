import { disiaiUrl } from "@/lib/disiai/config";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

export async function GET(_: Request, { params }: RouteContext) {
  const { path } = await params;
  if (path.some((segment) => segment === ".." || segment === ".")) {
    return Response.json({ error: "Path tidak valid" }, { status: 400 });
  }

  try {
    const response = await fetch(disiaiUrl(`/media/${path.join("/")}`), {
      cache: "no-store",
    });
    if (!response.ok) {
      return new Response(null, { status: response.status });
    }

    return new Response(await response.arrayBuffer(), {
      headers: {
        "Cache-Control": "no-store",
        "Content-Type":
          response.headers.get("content-type") ?? "application/octet-stream",
      },
      status: 200,
    });
  } catch {
    return Response.json(
      { error: "DISIAI backend tidak dapat dihubungi" },
      { status: 503 }
    );
  }
}
