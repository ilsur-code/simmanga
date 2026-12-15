export type Match = { pct: number; good: string[]; bad: string[] };

export type Card = {
  slug: string;
  title: string;
  original?: string | null;
  cover?: string | null;
  type?: string | null;
  year?: string | null;
  rating?: number | null;
  votes?: number | null;
  age?: string | null;
  url: string;
};

export type SimilarItem = Card & {
  reason?: string | null;
  votes_similar: number;
  tags: string[];
  in_library?: string | null;
  match?: Match;
};

export type TitleData = Card & {
  summary?: string | null;
  genres: string[];
  tags: string[];
  status?: string | null;
  in_library?: string | null;
  similar: (Card & { reason?: string | null })[];
  match?: Match;
  close_to?: { slug: string; title: string }[];
};

export type Pick = Card & { match: Match; because: string[] };
export type ListItem = { slug: string; title: string; cover?: string | null };

export type Profile =
  | { stage: "none" }
  | { stage: "list" | "details" | "picks"; done: number; total: number }
  | { stage: "error"; error: string }
  | {
      stage: "done";
      summary: { total: number; counts: Record<string, number>; likes: string[]; dislikes: string[]; genres?: { name: string; pct: number }[] };
      lists: Record<string, ListItem[]>;
      picks: Pick[];
      updated: number;
      demo?: boolean;
    };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError(0, "Нет связи");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, body?.detail ?? "Ошибка сервера");
  }
  return res.json();
}

export const withUser = (path: string, user: string | null) =>
  user ? `${path}${path.includes("?") ? "&" : "?"}user=${encodeURIComponent(user)}` : path;

export const STATUS_LABEL: Record<string, string> = {
  reading: "Читаю",
  planned: "В планах",
  completed: "Прочитано",
  dropped: "Брошено",
  favorite: "Любимое",
};

export type FeedItem = Card & { tags: string[]; because: string[]; match?: Match };
export type CollectionBrief = {
  id: number;
  name: string;
  description?: string | null;
  count: number;
  likes: number;
  views?: number | null;
  spoiler: boolean;
  url: string;
  covers: Card[];
  slugs: string[];
};
export type Collection = Omit<CollectionBrief, "covers" | "slugs"> & { items: Card[] };
