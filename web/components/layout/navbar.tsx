"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "framer-motion";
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
    <motion.header
      initial={{ y: -24, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
      className="sticky top-0 z-30 border-b border-white/5 bg-neutral-950/80 backdrop-blur-md"
    >
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3.5">
        <Link href="/" className="flex items-center gap-2 text-sm font-semibold text-neutral-100">
          <motion.span
            whileHover={{ rotate: -8, scale: 1.08 }}
            transition={{ type: "spring", stiffness: 300, damping: 15 }}
            className="flex h-7 w-7 items-center justify-center rounded-md bg-gradient-to-br from-emerald-400 to-emerald-600 shadow-[0_0_20px_-4px_rgba(16,185,129,0.6)]"
          >
            <Swords className="h-4 w-4 text-neutral-950" />
          </motion.span>
          <span className="hidden sm:inline">World Cup Predictor</span>
        </Link>

        <nav className="relative flex items-center gap-1 rounded-full border border-white/5 bg-white/[0.02] p-1">
          {LINKS.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={cn(
                  "relative rounded-full px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm",
                  active ? "text-emerald-400" : "text-neutral-400 hover:text-neutral-100"
                )}
              >
                {active && (
                  <motion.span
                    layoutId="nav-active-pill"
                    className="absolute inset-0 rounded-full bg-emerald-500/15"
                    transition={{ type: "spring", stiffness: 400, damping: 32 }}
                  />
                )}
                <span className="relative">{link.label}</span>
              </Link>
            );
          })}
        </nav>

        <motion.a
          href="https://github.com"
          target="_blank"
          rel="noreferrer"
          whileHover={{ y: -2 }}
          whileTap={{ scale: 0.92 }}
          className="flex h-8 w-8 items-center justify-center rounded-full border border-white/5 text-neutral-400 transition-colors hover:border-white/10 hover:text-neutral-100"
          aria-label="View source on GitHub"
        >
          <ExternalLink className="h-4 w-4" />
        </motion.a>
      </div>
    </motion.header>
  );
}
