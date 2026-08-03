"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ExternalLink, Swords } from "lucide-react";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/", label: "Predict" },
  { href: "/model", label: "How it works" },
  { href: "/validation", label: "Validation" },
];

export function Navbar() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-30 border-b border-white/5 bg-neutral-950/80 backdrop-blur-md">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3.5">
        <Link href="/" className="flex items-center gap-2 text-sm font-semibold text-neutral-100">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-gradient-to-br from-emerald-400 to-emerald-600 shadow-[0_0_20px_-4px_rgba(16,185,129,0.6)]">
            <Swords className="h-4 w-4 text-neutral-950" />
          </span>
          <span className="hidden sm:inline">World Cup Predictor</span>
        </Link>

        <nav className="flex items-center gap-1 rounded-full border border-white/5 bg-white/[0.02] p-1">
          {LINKS.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={cn(
                  "rounded-full px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm",
                  active ? "bg-emerald-500/15 text-emerald-400" : "text-neutral-400 hover:text-neutral-100"
                )}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <a
          href="https://github.com"
          target="_blank"
          rel="noreferrer"
          className="flex h-8 w-8 items-center justify-center rounded-full border border-white/5 text-neutral-400 transition-colors hover:border-white/10 hover:text-neutral-100"
          aria-label="View source on GitHub"
        >
          <ExternalLink className="h-4 w-4" />
        </a>
      </div>
    </header>
  );
}
