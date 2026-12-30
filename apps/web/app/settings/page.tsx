"use client";

import useSWR from "swr";
import { LoadError } from "@/components/load-error";
import { ThemeToggle } from "@/components/shell";
import type { Config } from "@/lib/api";

export default function SettingsPage() {
  const { data, error, mutate } = useSWR<Config, Error>("/config");
  return (
    <div className="page">
      <h1>Settings</h1>
      <div className="panel flex items-center justify-between">
        <h2 className="font-medium">Color theme</h2>
        <ThemeToggle />
      </div>
      {error ? (
        <LoadError error={error} retry={() => mutate()} />
      ) : (
        data && (
          <section className="panel">
            <h2 className="font-medium">Language model</h2>
            <dl className="my-5 grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
              <dt>Provider</dt>
              <dd>
                {data.provider === "mock"
                  ? "Mock (offline)"
                  : data.provider === "ollama"
                    ? "Ollama (local)"
                    : "OpenAI-compatible"}
              </dd>
              <dt>Model</dt>
              <dd className="wrap-anywhere">{data.model}</dd>
            </dl>
            <p className="text-sm text-muted-foreground">
              Configured on the API server. Saving sessions makes no model
              calls.
            </p>
          </section>
        )
      )}
    </div>
  );
}
