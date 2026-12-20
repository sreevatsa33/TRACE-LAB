import { useState } from "react";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function InvestigationReports() {
  const [investigationId, setInvestigationId] = useState("");
  const [format, setFormat] = useState<"markdown" | "json">("markdown");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function exportReport() {
    setLoading(true);
    setError("");

    try {
      const params = new URLSearchParams({ format });
      if (investigationId.trim()) {
        params.set("investigation_id", investigationId.trim());
      }

      const response = await fetch(`${API}/reports/reliability?${params}`);
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail || `Report export failed (${response.status})`);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = format === "json" ? "trace-lab-report.json" : "trace-lab-report.md";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to export report");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="investigation-reports">
      <div>
        <span className="reports-eyebrow">TRACE ENGINE / EXPORT</span>
        <h2>Investigation reports.</h2>
        <p>Export recorded experiment evidence and reliability measurements.</p>
      </div>

      <div className="reports-controls">
        <label>
          <span>INVESTIGATION ID</span>
          <input
            value={investigationId}
            onChange={event => setInvestigationId(event.target.value)}
            placeholder="Leave empty for all investigations"
          />
        </label>

        <label>
          <span>REPORT FORMAT</span>
          <select value={format} onChange={event => setFormat(event.target.value as "markdown" | "json")}>
            <option value="markdown">Markdown</option>
            <option value="json">JSON</option>
          </select>
        </label>

        <button type="button" onClick={exportReport} disabled={loading}>
          {loading ? "GENERATING..." : "EXPORT REPORT"}
        </button>
      </div>

      <p className="reports-privacy">
        Reports exclude prompts and model outputs. Missing token, cost, retry, and recovery
        measurements remain unavailable instead of being fabricated.
      </p>
      {error && <p className="reports-error">{error}</p>}
    </section>
  );
}
