import type { Metadata } from "next";
import { Suspense } from "react";
import Image from "next/image";
import Link from "next/link";
import BluebyChatWidget from "@/components/BluebyChatWidget";
import Disclaimer from "@/components/Disclaimer";
import CampoBackground from "@/components/FieldBackground";
import { body } from "@/lib/fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "FarmGo | Planificación de cultivos",
  description: "Compara planes de rotación de cultivos para fincas de Texas.",
  icons: {
    icon: "/iconblueby.png",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body
        className={`${body.className} relative flex min-h-screen flex-col bg-page text-base text-navy antialiased`}
      >
        <CampoBackground />
        <header className="relative z-10 border-b border-navy/10 bg-white/80 px-4 py-3 backdrop-blur-md">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
            <Link href="/" className="flex items-center gap-3 text-xl font-bold text-navy">
              <Image
                src="/iconblueby.png"
                alt="Blueby, FarmGo mascot"
                width={36}
                height={36}
                unoptimized
                className="h-9 w-9 rounded-xl"
                style={{ imageRendering: "pixelated" }}
                priority
              />
              <span>FarmGo</span>
            </Link>
            <p className="hidden text-sm font-medium text-navy/60 sm:block">
              Cultivo planes for Texas fincas
            </p>
          </div>
        </header>
        <main className="relative z-10 mx-auto w-full max-w-5xl flex-1 px-4 py-4 sm:py-6">
          {children}
        </main>
        <div className="relative z-10">
          <Disclaimer />
        </div>
        <Suspense fallback={null}>
          <BluebyChatWidget />
        </Suspense>
      </body>
    </html>
  );
}