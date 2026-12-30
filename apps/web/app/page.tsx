"use client";

import { ArrowRight, Layers, LoaderCircle, Zap } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import { useSWRConfig } from "swr";
import { Suggestions } from "@/components/suggestions";
import { Button } from "@/components/ui/button";
import { createSession, sessions, type Mode } from "@/lib/api";

export default function NewResearch() {
  const router = useRouter();
  const { mutate } = useSWRConfig();
  const input = useRef<HTMLTextAreaElement>(null);
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<Mode>("quick");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    if (!question.trim()) {
      setError("Enter a research question first.");
      input.current?.focus();
      return;
    }
    setSaving(true);
    setError("");
    try {
      const session = await createSession(question.trim(), mode);
      void mutate(
        (key) => typeof key === "string" && key.startsWith(sessions + "?"),
      );
      router.push("/sessions/" + session.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save session.");
      setSaving(false);
    }
  }

  return (
    <div className="home mx-auto w-full max-w-[806px] pb-14">
      <div className="landscape mx-auto" aria-hidden="true" />
      <h1 className="mb-8 text-center font-serif text-[clamp(2rem,3.35vw,3rem)] leading-[1.12] tracking-[-0.046em]">
        What would you like to <em>research?</em>
      </h1>
      <form
        className="composer rounded-[22px] border bg-card p-4 sm:p-5"
        onSubmit={save}
      >
        <textarea
          aria-label="Research question"
          ref={input}
          value={question}
          disabled={saving}
          onChange={(e) => {
            setQuestion(e.target.value);
            setError("");
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
          maxLength={2000}
          rows={3}
          placeholder="Ask a research question or describe a topic…"
          className="block min-h-24 w-full resize-none px-1 pt-1 text-base leading-relaxed outline-none! placeholder:text-muted-foreground/85 sm:text-[17px]"
        />
        {error && (
          <p
            className="mb-3 px-1 text-sm text-red-600 dark:text-red-400"
            role="alert"
          >
            {error}
          </p>
        )}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <fieldset
            className="flex rounded-xl border border-border/60 bg-muted p-1"
            disabled={saving}
          >
            <legend className="sr-only">Research mode</legend>
            {(["quick", "deep"] as const).map((value) => {
              const Icon = value === "quick" ? Zap : Layers;
              return (
                <label key={value} className="mode-choice">
                  <input
                    className="sr-only"
                    type="radio"
                    name="mode"
                    value={value}
                    checked={mode === value}
                    onChange={() => setMode(value)}
                  />
                  <Icon size={16} />
                  {value}
                </label>
              );
            })}
          </fieldset>
          <Button
            type="submit"
            disabled={saving}
            title="Create session (Ctrl or ⌘ + Enter)"
            className="h-11 gap-3 rounded-xl px-5 max-[430px]:w-full"
          >
            {saving ? (
              <>
                Saving <LoaderCircle size={17} className="animate-spin" />
              </>
            ) : (
              <>
                Create session <ArrowRight size={17} />
              </>
            )}
          </Button>
        </div>
      </form>
      <Suggestions
        onSelect={(value) => {
          if (!saving) {
            setQuestion(value);
            setError("");
            input.current?.focus();
          }
        }}
      />
    </div>
  );
}
