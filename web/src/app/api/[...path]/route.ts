// Демо без Python API: отвечает из снимка web/src/demo/data.json (python -m api.snapshot).
// Работает, только когда API_URL не задан: иначе /api/* уходит на сервер (rewrites в next.config.ts).
import data from "@/demo/data.json";

type Item = { slug: string; title: string; original?: string | null };
const demo = data as unknown as {
  user: string;
  profile: Record<string, unknown>;
  similar: Record<string, unknown>;
  title: Record<string, Item>;
  feed: Record<string, { items: unknown[] }>;
  collections: { items: unknown[] };
  collection: Record<string, unknown>;
};

const notFound = () => Response.json({ detail: "В демо нет этого тайтла" }, { status: 404 });

export async function GET(req: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const [kind, arg] = (await params).path;
  if (kind === "profile") return Response.json({ ...demo.profile, demo: true });
  if (kind === "similar") return demo.similar[arg] ? Response.json(demo.similar[arg]) : notFound();
  if (kind === "title") return demo.title[arg] ? Response.json(demo.title[arg]) : notFound();
  if (kind === "feed") {
    const feed = demo.feed[new URL(req.url).searchParams.get("kind") ?? "for_you"];
    return feed ? Response.json({ ...feed, personal: true }) : notFound();
  }
  if (kind === "collections") return Response.json(demo.collections);
  if (kind === "collection") return demo.collection[arg] ? Response.json(demo.collection[arg]) : notFound();
  if (kind === "search") {
    const q = (new URL(req.url).searchParams.get("q") ?? "").toLowerCase().trim();
    const items = Object.values(demo.title)
      .filter((t) => q.length >= 2 && `${t.title} ${t.original ?? ""}`.toLowerCase().includes(q))
      .slice(0, 12);
    return Response.json({ items });
  }
  return notFound();
}

export async function POST() {
  return Response.json({ user: demo.user, demo: true });
}
