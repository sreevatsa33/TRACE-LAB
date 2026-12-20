import { useEffect, useState } from "react";

type Profile = {
  runs: number;
  successes: number;
  failures: number;
  success_rate: number | null;
  failure_rate: number | null;
  latency_p50_ms: number | null;
  latency_p95_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
  estimated_cost_usd: number | null;
};

type Fingerprint = {
  experiment_count: number;
  run_count: number;
  overall: Profile;
  models: Array<Profile & { model: string }>;
  failure_distribution: Record<string, number>;
  coverage: Record<string, string>;
};

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

function metric(value: number | null, suffix = "") {
  return value === null ? "Unavailable" : `${value.toLocaleString()}${suffix}`;
}

function ProfileCard({ title, profile }: { title: string; profile: Profile }) {
  const metrics = [
    ["Success rate", metric(profile.success_rate, "%")],
    ["Failure rate", metric(profile.failure_rate, "%")],
    ["p50 latency", metric(profile.latency_p50_ms, " ms")],
    ["p95 latency", metric(profile.latency_p95_ms, " ms")],
    ["Prompt tokens", metric(profile.prompt_tokens)],
    ["Completion tokens", metric(profile.completion_tokens)],
    ["Total tokens", metric(profile.total_tokens)],
    ["Estimated cost", profile.estimated_cost_usd === null ? "Unconfigured" : `$${profile.estimated_cost_usd}`],
  ];

  return (
    <section className="fingerprint-profile">
      <div className="fingerprint-profile-heading">
        <h3>{title}</h3>
        <span>{profile.runs} runs</span>
      </div>
      <div className="fingerprint-metrics">
        {metrics.map(([label, value]) => (
          <div className="fingerprint-metric" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="fingerprint-run-summary">
        <span>{profile.successes} successful</span>
        <span>{profile.failures} failed</span>
      </div>
    </section>
  );
}

export default function ReliabilityFingerprint() {
  const [investigationId, setInvestigationId] = useState("");
  const [data, setData] = useState<Fingerprint | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    const query = investigationId.trim()
      ? `?investigation_id=${encodeURIComponent(investigationId.trim())}`
      : "";

    fetch(`${API}/reliability/fingerprint${query}`)
      .then(async response => {
        if (!response.ok) throw new Error(`API returned ${response.status}`);
        return response.json();
      })
      .then(result => {
        if (active) setData(result);
      })
      .catch(reason => {
        if (active) setError(reason instanceof Error ? reason.message : "Unable to load fingerprint");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [investigationId]);

  return (
    <section className="reliability-fingerprint">
      <div className="fingerprint-header">
        <div>
          <span className="fingerprint-eyebrow">TRACE ENGINE / RELIABILITY</span>
          <h2>Reliability fingerprint.</h2>
          <p>Evidence-backed performance profile from recorded counterfactual experiments.</p>
        </div>
        <label className="fingerprint-filter">
          <span>INVESTIGATION FILTER</span>
          <input
            value={investigationId}
            onChange={event => setInvestigationId(event.target.value)}
            placeholder="All investigations"
          />
        </label>
      </div>

      {loading && <p className="fingerprint-state">Calculating reliability profile...</p>}
      {error && <p className="fingerprint-error">{error}</p>}

      {data && !loading && (
        <>
          <div className="fingerprint-overview">
            <div><span>EXPERIMENTS</span><strong>{data.experiment_count}</strong></div>
            <div><span>MODEL RUNS</span><strong>{data.run_count}</strong></div>
            <div><span>MODELS PROFILED</span><strong>{data.models.length}</strong></div>
          </div>

          <ProfileCard title="Overall reliability" profile={data.overall} />

          <div className="fingerprint-section-heading">
            <h3>Model profiles</h3>
            <span>BASELINE / INTERVENTION</span>
          </div>
          {data.models.length === 0 ? (
            <p className="fingerprint-state">No experiment records found for this filter.</p>
          ) : (
            <div className="fingerprint-models">
              {data.models.map(model => (
                <ProfileCard key={model.model} title={model.model} profile={model} />
              ))}
            </div>
          )}

          <section className="fingerprint-failures">
            <div className="fingerprint-section-heading">
              <h3>Failure distribution</h3>
              <span>RECORDED FAILURE TYPES</span>
            </div>
            {Object.keys(data.failure_distribution).length === 0 ? (
              <p>No recorded failures.</p>
            ) : (
              Object.entries(data.failure_distribution).map(([reason, count]) => (
                <div className="fingerprint-failure-row" key={reason}>
                  <span>{reason}</span><strong>{count}</strong>
                </div>
              ))
            )}
          </section>

          <section className="fingerprint-coverage">
            <h3>Measurement coverage</h3>
            {Object.entries(data.coverage).map(([key, value]) => (
              <div key={key}>
                <strong>{key.replaceAll("_", " ")}</strong>
                <span>{value}</span>
              </div>
            ))}
          </section>
        </>
      )}
    </section>
  );
}
