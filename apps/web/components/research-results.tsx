import useSWR from "swr";
import { LoadError } from "./load-error";

interface Source {
  id: string;
  title: string;
  url: string | null;
  provider: string;
}

interface Finding {
  id: string;
  text: string;
  verdict: string;
}

interface Mapping {
  id: string;
  source_id: string;
  claim_id: string;
  chunk_id: string;
  page_number: number | null;
  citation: string;
  quote: string;
  stance: string;
}

export function ResearchResults({ path }: { path: string }) {
  const report = useSWR<{ markdown: string }, Error>(path + "/report");
  const sources = useSWR<Source[], Error>(path + "/sources");
  const findings = useSWR<Finding[], Error>(path + "/claims");
  const mappings = useSWR<Mapping[], Error>(path + "/evidence");
  const failure = [report, sources, findings, mappings].find((r) => r.error);
  if (failure?.error) {
    return (
      <LoadError error={failure.error} retry={() => void failure.mutate()} />
    );
  }
  if (!report.data || !sources.data || !findings.data || !mappings.data)
    return <p className="mt-6">Loading report and citations…</p>;

  return (
    <>
      <article className="panel text-sm leading-6 wrap-anywhere">
        {/* Only our fixed headings and citation markers get markup. All text is escaped by React. */}
        {report.data.markdown.split("\n").map((line, i) => {
          if (line.startsWith("# "))
            return (
              <h2 key={i} className="font-serif text-3xl">
                {line.slice(2)}
              </h2>
            );
          if (line.startsWith("## "))
            return (
              <h3 key={i} className="mt-5 mb-1 font-semibold">
                {line.slice(3)}
              </h3>
            );
          if (!line) return null;
          return (
            <p key={i} className="mb-2">
              {line.split(/(\[E\d+\])/).map((part, j) =>
                /^\[E\d+\]$/.test(part) ? (
                  <a
                    key={j}
                    className="font-medium text-primary underline"
                    href={"#ref-" + part.slice(1, -1)}
                  >
                    {part}
                  </a>
                ) : (
                  part
                ),
              )}
            </p>
          );
        })}
      </article>
      <section className="panel text-sm wrap-anywhere">
        <h2 className="font-semibold">Claims and evidence</h2>
        {!findings.data.length && (
          <p className="mt-3">No claims were extracted.</p>
        )}
        {findings.data.map((claim) => (
          <div key={claim.id} className="mt-4 border-t pt-4">
            <p className="text-xs font-semibold uppercase text-muted-foreground">
              {claim.verdict.replaceAll("_", " ")}
            </p>
            <p className="mt-1 font-medium">{claim.text}</p>
            {mappings
              .data!.filter((m) => m.claim_id === claim.id)
              .map((m) => {
                const source = sources.data!.find((s) => s.id === m.source_id);
                const first = mappings.data!.find(
                  (row) => row.citation === m.citation,
                );
                return (
                  <div
                    key={m.id}
                    id={m.id === first?.id ? "ref-" + m.citation : undefined}
                    className="mt-3 scroll-mt-20 rounded-xl bg-muted p-4"
                  >
                    <p>
                      [{m.citation}] {source?.title} · {source?.provider}
                      {m.page_number && " · Page " + m.page_number} · {m.stance}
                    </p>
                    <blockquote className="my-2 max-h-52 overflow-auto border-l-2 border-primary pl-3 whitespace-pre-wrap">
                      {m.quote}
                    </blockquote>
                    {source?.url && /^https?:\/\//i.test(source.url) && (
                      <a
                        href={source.url}
                        className="underline"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {source.url}
                      </a>
                    )}
                    <p className="mt-2 text-xs text-muted-foreground">
                      Chunk {m.chunk_id}
                    </p>
                  </div>
                );
              })}
          </div>
        ))}
      </section>
    </>
  );
}
