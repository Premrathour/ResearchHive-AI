import { readFile } from "node:fs/promises";
import path from "node:path";
import { Heading } from "@/components/workspace";

export const dynamic = "force-dynamic";

type Sample = { n: number; median: number | null; p95: number | null };
type Method = {
  correctness: number | null;
  task_success: number | null;
  supported_rate: number | null;
  validity: number | null;
  llm_calls: number;
  latency_ms: { first: Sample; warm: Sample; all: Sample };
  stages_ms: Record<string, Sample>;
  invalid?: number;
  references?: number;
};
type Summary = {
  mode: "local" | "mock";
  timestamp: string;
  dataset: string;
  model: string;
  encoder: string;
  cases: number;
  repeat: number;
  context: number;
  errors: number;
  skipped: number;
  suite: string;
  retrieval: {
    method: string;
    k: number;
    n: number;
    precision: number;
    recall: number;
    mrr: number;
    hit_rate: number;
  }[];
  methods: Record<string, Method>;
  verification?: {
    accuracy: number;
    macro_f1: number;
    false_supports: number;
    labels: string[];
    matrix: number[][];
  };
};

function pct(n: number | null) {
  return n == null ? "—" : (100 * n).toFixed(1) + "%";
}
function ms(n: number | null) {
  return n == null ? "—" : n.toFixed(2);
}
function Grid({
  headers,
  rows,
}: {
  headers: string[];
  rows: (string | number)[][];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm whitespace-nowrap tabular-nums">
        <thead>
          <tr>
            {headers.map((h) => (
              <th
                key={h}
                scope="col"
                className="px-3 py-3 font-medium text-muted-foreground"
              >
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, ...rest], i) => (
            <tr key={i} className="border-t">
              <th scope="row" className="px-3 py-3 font-medium">
                {label}
              </th>
              {rest.map((v, j) => (
                <td key={j} className="px-3 py-3">
                  {v}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Only read aggregate artifacts at fixed paths. Never expose row-level model output.
async function panel(mode: Summary["mode"]) {
  const title = mode === "local" ? "Local inference" : "Mock evaluation";
  try {
    const file = path.join(
      process.cwd(),
      "../../ml/evaluation/results",
      mode,
      "summary.json",
    );
    const data: Summary = JSON.parse(await readFile(file, "utf8"));
    if (data.mode !== mode || !Array.isArray(data.retrieval) || !data.methods)
      throw Error();
    const v = data.verification;
    const methods = Object.entries(data.methods);
    const comparisons = methods.filter(([key]) =>
      ["direct", "single", "graph"].includes(key),
    );
    const stages = methods.filter(([key]) =>
      ["graph", "combined_fixture"].includes(key),
    );
    return (
      <section className="panel min-w-0 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="section-title">{title}</h2>
          <span className="tag">
            {new Date(data.timestamp)
              .toISOString()
              .slice(0, 16)
              .replace("T", " ")}{" "}
            UTC
          </span>
        </div>
        {mode === "mock" && (
          <p className="notice">
            Deterministic fixtures · No real model inference. The direct mock
            abstains and the verifier checks literal matches.
          </p>
        )}
        <div className="subtext space-y-1 wrap-anywhere">
          <p>
            {data.dataset} · {data.cases} cases × {data.repeat} · {data.suite}{" "}
            suite
          </p>
          <p>
            {data.model} · {data.encoder} · {data.context} token context
          </p>
        </div>
        {(data.errors > 0 || data.skipped > 0) && (
          <p className="failure">
            {data.errors} errors · {data.skipped} skipped. Metrics cover
            successful executions only. Inspect results.json.
          </p>
        )}
        {data.retrieval.length > 0 && (
          <>
            <h3 className="font-semibold">Page retrieval</h3>
            <Grid
              headers={[
                "Method",
                "K",
                "Scored",
                "Precision",
                "Recall",
                "MRR",
                "Hit rate",
              ]}
              rows={data.retrieval.map((r) => [
                r.method,
                r.k,
                r.n,
                pct(r.precision),
                pct(r.recall),
                r.mrr?.toFixed(3) ?? "—",
                pct(r.hit_rate),
              ])}
            />
          </>
        )}
        {v && (
          <>
            <h3 className="font-semibold">Verification · confusion matrix</h3>
            <p className="subtext">
              Accuracy {pct(v.accuracy)} · Macro F1 {v.macro_f1.toFixed(3)} ·
              False support decisions {v.false_supports}
            </p>
            <Grid
              headers={["Actual ↓ / predicted →", ...v.labels]}
              rows={v.labels.map((label, i) => [label, ...v.matrix[i]])}
            />
          </>
        )}
        {comparisons.length > 0 && (
          <>
            <h3 className="font-semibold">Answer comparison</h3>
            <Grid
              headers={[
                "Method",
                "Finding recall",
                "Exact success",
                "Literal support",
                "Valid citations",
                "Mean calls",
              ]}
              rows={comparisons.map(([name, r]) => [
                name,
                pct(r.correctness),
                pct(r.task_success),
                pct(r.supported_rate),
                pct(r.validity),
                r.llm_calls.toFixed(2),
              ])}
            />
            <p className="subtext">
              Exact matching can miss paraphrases. A valid citation only
              confirms the link. A dash means the metric is undefined.
            </p>
          </>
        )}
        {methods.length > 0 && (
          <>
            <h3 className="font-semibold">Execution latency · ms</h3>
            <Grid
              headers={["Method", "N", "First", "Warm median", "Warm p95"]}
              rows={methods.map(([name, r]) => [
                name,
                r.latency_ms.all.n,
                ms(r.latency_ms.first.median),
                ms(r.latency_ms.warm.median),
                ms(r.latency_ms.warm.p95),
              ])}
            />
          </>
        )}
        {stages.map(([name, r]) => (
          <div key={name}>
            <h3 className="font-semibold">
              {name === "graph" ? "Agent timings" : "Combined fixture timings"}{" "}
              · ms
            </h3>
            <Grid
              headers={["Stage", "N", "Median", "p95"]}
              rows={Object.entries(r.stages_ms).map(([key, s]) => [
                key,
                s.n,
                ms(s.median),
                ms(s.p95),
              ])}
            />
          </div>
        ))}
      </section>
    );
  } catch (error) {
    const absent = (error as NodeJS.ErrnoException).code === "ENOENT";
    return (
      <section className="panel flex flex-wrap items-center justify-between gap-3">
        <h2 className="section-title">{title}</h2>
        <span className="tag">
          {absent ? "Not Yet Evaluated" : "Unreadable summary"}
        </span>
        <p className="subtext w-full">
          Run the {mode} evaluation from the repository root and reload this
          page.
        </p>
      </section>
    );
  }
}

export default async function Evaluation() {
  return (
    <div className="page space-y-5">
      <Heading
        title="Evaluation and Benchmarks"
        description="Local results from the latest run of each mode. The small synthetic corpus covers project-specific checks."
      />
      {await panel("local")}
      {await panel("mock")}
    </div>
  );
}
