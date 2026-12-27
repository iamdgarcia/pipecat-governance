import { useEffect, useState } from "react";
import { TooltipProvider } from "@/components/ui/tooltip";

import { api, type Branding } from "./api";
import { applyBranding } from "./branding";
import { SessionsTab } from "./tabs/Sessions";
import { ScenariosTab } from "./tabs/Scenarios";
import { RunsTab } from "./tabs/Runs";

const TABS = [
  ["sessions", "Sessions"],
  ["scenarios", "Scenarios"],
  ["runs", "Runs"],
] as const;

type Tab = (typeof TABS)[number][0];

export default function App() {
  const [tab, setTab] = useState<Tab>("sessions");
  const [brand, setBrand] = useState({ name: "Governance Console", logo: "" });
  const [bootErr, setBootErr] = useState("");

  useEffect(() => {
    api<Branding>("/api/config")
      .then((cfg) => {
        applyBranding(cfg);
        setBrand({ name: cfg.name || "Governance Console", logo: cfg.logo || "" });
      })
      .catch((e) => setBootErr(String(e)));
  }, []);

  return (
    <TooltipProvider>
      <div className="min-h-screen">
      <header className="flex items-center gap-3 bg-brand px-4 py-2.5 text-brand-ink">
        {brand.logo && <img src={brand.logo} alt="" className="h-6 w-auto" />}
        <h1 className="text-base font-semibold">{brand.name}</h1>
        <nav className="ml-4 flex gap-1">
          {TABS.map(([key, label]) => (
            <button
              key={key}
              onClick={() => setTab(key)}
              className={`cursor-pointer rounded-md px-3 py-1.5 text-sm transition-opacity ${
                tab === key ? "bg-white/20 font-medium opacity-100" : "opacity-75 hover:opacity-100"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>
      {bootErr && (
        <p className="bg-panel px-4 py-1.5 text-xs text-bad">
          {bootErr} — is the governance server running on :8000?
        </p>
      )}
      <main className="mx-auto max-w-5xl p-4">
        {tab === "sessions" && <SessionsTab />}
        {tab === "scenarios" && <ScenariosTab />}
        {tab === "runs" && <RunsTab />}
      </main>
      </div>
    </TooltipProvider>
  );
}
