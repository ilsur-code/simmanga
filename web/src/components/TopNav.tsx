"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import { TABS } from "./BottomNav";

/** Навигация сверху на планшете и ноутбуке (на телефоне — нижняя панель). */
export function TopNav() {
  const path = usePathname();
  return (
    <header className="sticky top-0 z-20 hidden border-b border-bd bg-bg/90 backdrop-blur md:block">
      <nav aria-label="Разделы" className="mx-auto flex h-16 max-w-5xl items-center gap-8 px-6">
        <Link href="/" className="text-lg font-bold tracking-tight">похожее<span className="text-ac">.</span></Link>
        <div className="flex gap-1">
          {TABS.map(({ href, label, icon: Icon, match }) => {
            const active = match(path);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={clsx("press flex h-10 items-center gap-2 rounded-xl px-3 text-sm font-medium", active ? "bg-s1 text-tx" : "text-mu hover:text-tx")}
              >
                <Icon size={18} aria-hidden className={active ? "text-ac" : undefined} />
                {label}
              </Link>
            );
          })}
        </div>
      </nav>
    </header>
  );
}
