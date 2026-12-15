"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Search, LayoutGrid, GalleryHorizontalEnd, User } from "lucide-react";
import clsx from "clsx";

export const TABS = [
  { href: "/", label: "Похожее", icon: Search, match: (p: string) => p === "/" || p.startsWith("/similar") || p.startsWith("/title") },
  { href: "/feed", label: "Лента", icon: LayoutGrid, match: (p: string) => p.startsWith("/feed") || p.startsWith("/collection") },
  { href: "/games", label: "Игры", icon: GalleryHorizontalEnd, match: (p: string) => p.startsWith("/games") },
  { href: "/me", label: "Я", icon: User, match: (p: string) => p.startsWith("/me") },
];

export function BottomNav() {
  const path = usePathname();
  return (
    <nav
      aria-label="Разделы"
      className="fixed inset-x-0 bottom-0 z-20 mx-auto flex max-w-[480px] md:hidden border-t border-bd bg-bg/95 pb-[env(safe-area-inset-bottom)] backdrop-blur"
    >
      {TABS.map(({ href, label, icon: Icon, match }) => {
        const active = match(path);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={clsx(
              "press flex h-16 flex-1 flex-col items-center justify-center gap-1 text-[11px] font-medium",
              active ? "text-ac" : "text-mu",
            )}
          >
            <Icon size={22} strokeWidth={active ? 2.25 : 2} aria-hidden />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
