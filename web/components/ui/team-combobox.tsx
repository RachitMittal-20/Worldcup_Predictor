"use client";

import * as React from "react";
import { Check, ChevronDown, Search } from "lucide-react";
import { cn } from "@/lib/utils";
import type { TeamOut } from "@/lib/api";

interface TeamComboboxProps {
  teams: TeamOut[];
  value: string | null;
  onChange: (team: string) => void;
  placeholder?: string;
  excludeTeam?: string | null;
  label: string;
}

export function TeamCombobox({ teams, value, onChange, placeholder, excludeTeam, label }: TeamComboboxProps) {
  const [open, setOpen] = React.useState(false);
  const [query, setQuery] = React.useState("");
  const containerRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const filtered = teams
    .filter((t) => t.name !== excludeTeam)
    .filter((t) => t.name.toLowerCase().includes(query.toLowerCase()))
    .slice(0, 40);

  return (
    <div className="flex flex-col gap-1.5" ref={containerRef}>
      <label className="text-xs font-medium uppercase tracking-wide text-neutral-500">{label}</label>
      <div className="relative">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-haspopup="listbox"
          aria-expanded={open}
          className={cn(
            "flex w-full items-center justify-between rounded-md border border-neutral-700 bg-neutral-900 px-3 py-2.5 text-sm text-neutral-100",
            "hover:border-neutral-600 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          )}
        >
          <span className={value ? "text-neutral-100" : "text-neutral-500"}>{value ?? placeholder ?? "Select a team"}</span>
          <ChevronDown className="h-4 w-4 text-neutral-500" />
        </button>

        {open && (
          <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-md border border-neutral-700 bg-neutral-900 shadow-xl">
            <div className="flex items-center gap-2 border-b border-neutral-800 px-3 py-2">
              <Search className="h-4 w-4 text-neutral-500" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search teams..."
                className="w-full bg-transparent text-sm text-neutral-100 placeholder:text-neutral-500 focus:outline-none"
              />
            </div>
            <ul role="listbox" className="max-h-64 overflow-y-auto py-1">
              {filtered.length === 0 && (
                <li className="px-3 py-2 text-sm text-neutral-500">No teams found</li>
              )}
              {filtered.map((team) => (
                <li key={team.name}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={team.name === value}
                    onClick={() => {
                      onChange(team.name);
                      setOpen(false);
                      setQuery("");
                    }}
                    className="flex w-full items-center justify-between px-3 py-2 text-left text-sm text-neutral-200 hover:bg-neutral-800"
                  >
                    <span className="flex items-center gap-2">
                      {team.name === value && <Check className="h-3.5 w-3.5 text-emerald-500" />}
                      {team.name}
                    </span>
                    <span className="text-xs text-neutral-500">{Math.round(team.elo)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
