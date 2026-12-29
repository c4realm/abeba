import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState, type FormEvent } from "react";

import { ApiError, apiRequest } from "../lib/api";
import { formatBirr, formatDateTime, shortHash } from "../lib/format";
import type {
  AdminOverview,
  AnnualCommissionRecord,
  ComplianceItem,
  IncidentCase,
  MessageReportItem,
} from "../types/api";
import { Button, ErrorBanner, LoadingState, StatusBadge, SuccessBanner } from "./ui";

export function AdminOverviewPanel() {
  const query = useQuery({
    queryKey: ["admin", "overview"],
    queryFn: () => apiRequest<AdminOverview>("/api/v1/admin/overview/"),
  });

  if (query.isLoading) return <LoadingState />;
  if (query.isError || !query.data) {
    return (
      <ErrorBanner message={(query.error as ApiError)?.message ?? "Failed to load overview."} />
    );
  }

  const d = query.data;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ["Registered members", String(d.platform.total_users), "patch-top-indigo"],
          ["Active groups", String(d.platform.active_groups), "patch-top-emerald"],
          [
            "Verified payments",
            formatBirr(d.financial.confirmed_payments_total),
            "patch-top-ochre",
          ],
          [
            "Reconciliation drift",
            formatBirr(d.financial.reconciliation_total_drift),
            "patch-top-crimson",
          ],
        ].map(([label, val, accent]) => (
          <div key={label} className={`patch-card ${accent} p-4`}>
            <div className="text-xs font-semibold text-[var(--muted)]">{label}</div>
            <div className="mt-1 font-display text-2xl font-semibold tabular-nums">{val}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="patch-card p-5 space-y-2 text-sm">
          <h3 className="font-display text-lg font-semibold">Database & Audit Integrity</h3>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Engine</span>
            <span className="font-mono font-semibold uppercase">{d.database.engine}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Health</span>
            <StatusBadge value={d.database.healthy ? "confirmed" : "failed"} />
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Append-only enforcement</span>
            <span className="font-mono text-xs">{d.database.append_only_triggers}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Audit chain ({d.audit.count} rows)</span>
            <StatusBadge
              value={d.audit.ok ? "confirmed" : "failed"}
              label={d.audit.ok ? "Valid" : "Invalid"}
            />
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Head hash</span>
            <code className="font-mono text-xs">{shortHash(d.audit.head_hash, 16)}</code>
          </div>
        </section>

        <section className="patch-card p-5 space-y-2 text-sm">
          <h3 className="font-display text-lg font-semibold">Operations & Fees</h3>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Open disputes</span>
            <span className="font-semibold tabular-nums">{d.compliance_ops.open_disputes}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Open incidents</span>
            <span className="font-semibold tabular-nums">{d.compliance_ops.open_incidents}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Open message reports</span>
            <span className="font-semibold tabular-nums">
              {d.compliance_ops.open_message_reports}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Annual platform commission</span>
            <span className="font-semibold">
              {Number(d.financial.commission_rate) * 100}% (
              {d.financial.commission_collection_enabled ? "Enabled" : "Disabled / Preview"})
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-[var(--muted)]">Fayda verified users</span>
            <span className="font-semibold tabular-nums">{d.platform.fayda_verified_users}</span>
          </div>
        </section>
      </div>

      <section className="patch-card p-5 space-y-3">
        <h3 className="font-display text-lg font-semibold">
          Integration Configuration Status (no secrets shown)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[var(--line)] text-xs text-[var(--muted)]">
              <tr>
                <th className="py-2 pr-3">Provider</th>
                <th className="py-2 pr-3">Environment</th>
                <th className="py-2 pr-3">Credentials</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Production</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]/60">
              {d.integrations.map((intg) => (
                <tr key={intg.provider}>
                  <td className="py-2.5 pr-3 font-semibold">{intg.provider}</td>
                  <td className="py-2.5 pr-3 font-mono text-xs">{intg.environment}</td>
                  <td className="py-2.5 pr-3">
                    {intg.credentials_configured ? "Configured" : "Not configured"}
                  </td>
                  <td className="py-2.5 pr-3">
                    <StatusBadge
                      value={intg.credentials_configured ? "due" : "draft"}
                      label={intg.status}
                    />
                  </td>
                  <td className="py-2.5 text-xs text-[var(--muted)]">{intg.production_access}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

export function AdminIncidentsPanel() {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("fraud_review");
  const [severity, setSeverity] = useState("medium");
  const [summary, setSummary] = useState("");
  const [groupId, setGroupId] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const incidentsQuery = useQuery({
    queryKey: ["admin", "incidents"],
    queryFn: () => apiRequest<{ results: IncidentCase[] }>("/api/v1/admin/incidents/"),
  });

  const createMutation = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      return apiRequest<IncidentCase>("/api/v1/admin/incidents/", {
        method: "POST",
        body: {
          title,
          category,
          severity,
          summary,
          ...(groupId.trim() ? { group_id: groupId.trim() } : {}),
        },
      });
    },
    onSuccess: (created) => {
      setTitle("");
      setSummary("");
      setGroupId("");
      setFeedback(`Case ${created.case_ref} opened.`);
      void queryClient.invalidateQueries({ queryKey: ["admin", "incidents"] });
    },
  });

  const exportMutation = useMutation({
    mutationFn: (incidentId: string) =>
      apiRequest<Record<string, unknown>>(`/api/v1/admin/incidents/${incidentId}/export/`, {
        method: "POST",
      }),
    onSuccess: (pkg) => {
      const blob = new Blob([JSON.stringify(pkg, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `evidence-${String(pkg.export_id ?? "case")}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setFeedback(
        `Evidence manifest exported (hash ${shortHash(String(pkg.manifest_hash ?? ""), 14)}).`,
      );
    },
  });

  return (
    <div className="space-y-6">
      {feedback && <SuccessBanner message={feedback} />}
      {(createMutation.isError || exportMutation.isError) && (
        <ErrorBanner
          message={((createMutation.error || exportMutation.error) as ApiError)?.message ?? "Error"}
        />
      )}

      <form
        onSubmit={(e) => createMutation.mutate(e)}
        className="patch-card patch-top-crimson space-y-3 p-5"
      >
        <h3 className="font-display text-lg font-semibold">Open Incident / Investigation Case</h3>
        <p className="text-xs text-[var(--muted)]">
          For authorized human review only. The platform never auto-accuses members or auto-files
          external reports.
        </p>
        <div className="grid gap-3 sm:grid-cols-3">
          <input
            type="text"
            required
            placeholder="Case title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="min-h-[44px] rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="min-h-[44px] rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="min-h-[44px] rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          >
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
        </div>
        <input
          type="text"
          placeholder="Optional Group UUID"
          value={groupId}
          onChange={(e) => setGroupId(e.target.value)}
          className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 font-mono text-xs"
        />
        <textarea
          rows={2}
          required
          minLength={10}
          placeholder="Summary of concern and preserved facts…"
          value={summary}
          onChange={(e) => setSummary(e.target.value)}
          className="w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 p-3 text-sm"
        />
        <Button type="submit" variant="danger" disabled={createMutation.isPending}>
          Open case
        </Button>
      </form>

      <section className="patch-card space-y-3 p-5">
        <h3 className="font-display text-lg font-semibold">Incident Cases</h3>
        {incidentsQuery.isLoading ? (
          <LoadingState />
        ) : (incidentsQuery.data?.results.length ?? 0) === 0 ? (
          <p className="text-sm text-[var(--muted)]">No incident cases recorded.</p>
        ) : (
          incidentsQuery.data?.results.map((c) => (
            <div
              key={c.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[var(--line)] p-3.5 text-sm"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <code className="font-mono text-xs font-bold text-[var(--indigo)]">
                    {c.case_ref}
                  </code>
                  <span className="font-semibold">{c.title}</span>
                  <StatusBadge
                    value={c.severity === "critical" || c.severity === "high" ? "late" : "due"}
                    label={c.severity}
                  />
                </div>
                <p className="mt-1 text-xs text-[var(--muted)]">{c.summary}</p>
              </div>
              <Button
                variant="secondary"
                disabled={exportMutation.isPending}
                onClick={() => exportMutation.mutate(c.id)}
              >
                <Download className="h-4 w-4" />
                Export evidence
              </Button>
            </div>
          ))
        )}
      </section>
    </div>
  );
}

export function AdminCompliancePanel() {
  const query = useQuery({
    queryKey: ["admin", "compliance"],
    queryFn: () => apiRequest<{ results: ComplianceItem[] }>("/api/v1/admin/compliance/"),
  });

  if (query.isLoading) return <LoadingState />;
  if (query.isError) return <ErrorBanner message="Could not load compliance register." />;

  return (
    <section className="patch-card patch-top-indigo space-y-3 p-5">
      <h3 className="font-display text-lg font-semibold">Regulatory & Compliance Register</h3>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[var(--line)] text-xs text-[var(--muted)]">
            <tr>
              <th className="py-2 pr-3">Requirement</th>
              <th className="py-2 pr-3">Source</th>
              <th className="py-2 pr-3">Applicability</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2">Next action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--line)]/60">
            {query.data?.results.map((item) => (
              <tr key={item.id}>
                <td className="py-2.5 pr-3 font-medium">{item.requirement}</td>
                <td className="py-2.5 pr-3 text-xs text-[var(--muted)]">{item.source}</td>
                <td className="py-2.5 pr-3 text-xs">{item.applicability.replace(/_/g, " ")}</td>
                <td className="py-2.5 pr-3">
                  <StatusBadge
                    value={
                      item.status === "complete"
                        ? "confirmed"
                        : item.status === "in_progress"
                          ? "due"
                          : "draft"
                    }
                    label={item.status.replace(/_/g, " ")}
                  />
                </td>
                <td className="py-2.5 text-xs text-[var(--muted)]">{item.next_action}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function AdminCommissionsPanel() {
  const query = useQuery({
    queryKey: ["admin", "commissions"],
    queryFn: () =>
      apiRequest<{ rate: string; collection_enabled: boolean; results: AnnualCommissionRecord[] }>(
        "/api/v1/admin/commissions/",
      ),
  });

  if (query.isLoading) return <LoadingState />;
  if (query.isError || !query.data)
    return <ErrorBanner message="Could not load commission report." />;

  return (
    <section className="patch-card patch-top-ochre space-y-3 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-display text-lg font-semibold">Annual 2% Platform Commission Report</h3>
        <StatusBadge
          value={query.data.collection_enabled ? "active" : "draft"}
          label={query.data.collection_enabled ? "Collection enabled" : "Preview only (disabled)"}
        />
      </div>
      <p className="text-xs text-[var(--muted)]">
        Separate from the Equb Charter 2% early-recipient premium. Rate:{" "}
        {Number(query.data.rate) * 100}% of unique settled contributions over 12 months.
      </p>
      {query.data.results.length === 0 ? (
        <p className="text-sm text-[var(--muted)]">No annual commission snapshots created yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[var(--line)] text-xs text-[var(--muted)]">
              <tr>
                <th className="py-2 pr-3">Member</th>
                <th className="py-2 pr-3">Period</th>
                <th className="py-2 pr-3">Eligible volume</th>
                <th className="py-2 pr-3">Commission</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]/60">
              {query.data.results.map((r) => (
                <tr key={r.id}>
                  <td className="py-2 pr-3">{r.user_name || r.user_phone}</td>
                  <td className="py-2 pr-3 text-xs">
                    {r.period_start} → {r.period_end}
                  </td>
                  <td className="py-2 pr-3 tabular-nums">{formatBirr(r.eligible_volume)}</td>
                  <td className="py-2 pr-3 font-semibold tabular-nums">
                    {formatBirr(r.commission_amount)}
                  </td>
                  <td className="py-2">
                    <StatusBadge value={r.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function AdminMessageReportsPanel() {
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ["admin", "message-reports"],
    queryFn: () => apiRequest<{ results: MessageReportItem[] }>("/api/v1/admin/message-reports/"),
  });

  const reviewMutation = useMutation({
    mutationFn: ({ id, status, remove }: { id: string; status: string; remove: boolean }) =>
      apiRequest(`/api/v1/admin/message-reports/${id}/review/`, {
        method: "POST",
        body: { status, resolution_note: "Reviewed via admin console", remove_message: remove },
      }),
    onSuccess: () => {
      setFeedback("Report updated.");
      void queryClient.invalidateQueries({ queryKey: ["admin", "message-reports"] });
    },
  });

  if (query.isLoading) return <LoadingState />;
  if (query.isError) return <ErrorBanner message="Could not load message reports." />;

  return (
    <section className="patch-card patch-top-crimson space-y-3 p-5">
      <h3 className="font-display text-lg font-semibold">Reported Group Messages</h3>
      {feedback && <SuccessBanner message={feedback} />}
      {(query.data?.results.length ?? 0) === 0 ? (
        <p className="text-sm text-[var(--muted)]">No reported messages.</p>
      ) : (
        query.data?.results.map((r) => (
          <div
            key={r.id}
            className="space-y-2 rounded-md border border-[var(--line)] p-3.5 text-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold">{r.group_name}</span>
              <StatusBadge value={r.status} />
            </div>
            <p className="text-xs text-[var(--muted)]">Reason: {r.reason}</p>
            <p className="rounded bg-[var(--bg)]/50 p-2 text-xs">{r.message_body}</p>
            <div className="flex items-center justify-between text-xs text-[var(--muted)]">
              <span>{formatDateTime(r.created_at)}</span>
              {r.status === "open" && (
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    onClick={() =>
                      reviewMutation.mutate({ id: r.id, status: "dismissed", remove: false })
                    }
                  >
                    Dismiss
                  </Button>
                  <Button
                    variant="danger"
                    onClick={() =>
                      reviewMutation.mutate({ id: r.id, status: "reviewed", remove: true })
                    }
                  >
                    Remove message
                  </Button>
                </div>
              )}
            </div>
          </div>
        ))
      )}
    </section>
  );
}
