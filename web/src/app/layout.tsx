import type { Metadata, Viewport } from "next";
import { Geist } from "next/font/google";
import { BottomNav } from "@/components/BottomNav";
import { TopNav } from "@/components/TopNav";
import "./globals.css";

const geist = Geist({ variable: "--font-geist-sans", subsets: ["latin", "cyrillic"] });

export const metadata: Metadata = {
  title: "simmanga — похожая манга по твоему вкусу",
  description: "Подбирает мангу, манхву и маньхуа по твоей библиотеке на MangaLib и объясняет, почему тебе зайдёт.",
};

export const viewport: Viewport = { themeColor: "#0B0C0F", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ru" className={`${geist.variable} antialiased`}>
      <body>
        <TopNav />
        <div className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col pb-[calc(64px+env(safe-area-inset-bottom))] md:min-h-0 md:max-w-5xl md:px-2 md:pb-12">
          {children}
        </div>
        <BottomNav />
      </body>
    </html>
  );
}
