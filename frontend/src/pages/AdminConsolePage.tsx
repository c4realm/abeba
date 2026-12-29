import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import {
  AdminCommissionsPanel,
  AdminCompliancePanel,
  AdminIncidentsPanel,
  AdminMessageReportsPanel,
  AdminOverviewPanel,
} from "../components/SystemAdminPanels";
import {
  Button,
  ErrorBanner,
  LoadingState,
  StatusBadge,
  SuccessBanner,
  WeaveBand,
} from "../components/ui";
import { ApiError, apiRequest } from "../lib/api";
import { formatBirr, formatDateTime, shortHash } from "../lib/format";
import type {
  AdminGroup,
  AuditVerifyResponse,
  Dispute,
  Paginated,
  SecurityEvent,
  StudentRegistryRecord,
  UserProfile,
} from "../types/api";

type AdminTab =
  | "overview"
  | "disputes"
  | "groups"
  | "users"
  | "security"
  | "audit"
  | "students"
  | "commissions"
  | "incidents"
  | "compliance"
  | "reports"
  | "contacts";

export function AdminConsolePage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<AdminTab>("overview");
  const [reasonInput, setReasonInput] = useState("");
  const [expectedHead, setExpectedHead] = useState("");
  const [studentForm, setStudentForm] = useState({
    student_id: "",
    full_name: "",
    institution: "",
    enrolled_until: "",
  });
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const disputesQuery = useQuery({
    queryKey: ["admin", "disputes"],
    queryFn: () => apiRequest<Paginated<Dispute>>("/api/v1/admin/disputes/"),
    enabled: tab === "disputes",
  });
  const groupsQuery = useQuery({
    queryKey: ["admin", "groups"],
    queryFn: () => apiRequest<Paginated<AdminGroup>>("/api/v1/admin/groups/"),
    enabled: tab === "groups",
  });
  const usersQuery = useQuery({
    queryKey: ["admin", "users"],
    queryFn: () => apiRequest<Paginated<UserProfile>>("/api/v1/admin/users/"),
    enabled: tab === "users",
  });
  const securityQuery = useQuery({
    queryKey: ["admin", "security"],
    queryFn: () => apiRequest<Paginated<SecurityEvent>>("/api/v1/admin/security-events/"),
    enabled: tab === "security",
  });
  const studentsQuery = useQuery({
    queryKey: ["admin", "students"],
    queryFn: () => apiRequest<Paginated<StudentRegistryRecord>>("/api/v1/admin/student-registry/"),
    enabled: tab === "students",
  });
  const auditQuery = useQuery({
    queryKey: ["admin", "audit", expectedHead],
    queryFn: () => {
      const q = expectedHead.trim()
        ? `?expected_head=${encodeURIComponent(expectedHead.trim())}`
        : "";
      return apiRequest<AuditVerifyResponse>(`/api/v1/admin/audit/verify/${q}`);
    },
    enabled: tab === "audit",
  });
  const contactsQuery = useQuery({
    queryKey: ["admin", "contacts"],
    queryFn: () =>
      apiRequest<{
        results: Array<{
          id: string;
          name: string;
          phone: string;
          email: string;
          category: string;
          message: string;
          created_at: string;
        }>;
      }>("/api/v1/admin/contacts/"),
    enabled: tab === "contacts",
  });

  const adminAction = useMutation({
    mutationFn: ({ path, body }: { path: string; body: unknown }) =>
      apiRequest(path, { method: "POST", body }),
    onMutate: () => {
      setErrMsg(null);
      setFeedback(null);
    },
    onSuccess: async () => {
      setReasonInput("");
      await queryClient.invalidateQueries({ queryKey: ["admin"] });
      setFeedback("Admin action recorded.");
    },
    onError: (err) => {
      setErrMsg(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    },
  });

  const addStudent = useMutation({
    mutationFn: (e: FormEvent) => {
      e.preventDefault();
      return apiRequest<StudentRegistryRecord>("/api/v1/admin/student-registry/", {
        method: "POST",
        body: studentForm,
      });
    },
    onSuccess: async () => {
      setStudentForm({ student_id: "", full_name: "", institution: "", enrolled_until: "" });
      await queryClient.invalidateQueries({ queryKey: ["admin", "students"] });
      setFeedback("Student registry record created.");
    },
    onError: (err) => {
      setErrMsg(err instanceof ApiError ? err.message : t("common.errorGeneric"));
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl font-semibold">{t("admin.title")}</h1>
        <p className="mt-1 text-sm text-[var(--muted)]">{t("admin.subtitle")}</p>
      </div>
      <WeaveBand />

      {errMsg && <ErrorBanner message={errMsg} />}
      {feedback && <SuccessBanner message={feedback} />}

      <div className="flex flex-wrap gap-1.5 border-b border-[var(--line)] pb-2">
        {(
          [
            ["overview", "Overview"],
            ["disputes", t("admin.tabs.disputes")],
            ["groups", t("admin.tabs.groups")],
            ["users", t("admin.tabs.users")],
            ["commissions", "Commissions"],
            ["incidents", "Incidents"],
            ["compliance", "Compliance"],
            ["reports", "Reports"],
            ["contacts", "Contacts"],
            ["security", t("admin.tabs.security")],
            ["audit", t("admin.tabs.audit")],
            ["students", t("admin.tabs.students")],
          ] as [AdminTab, string][]
        ).map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => setTab(k)}
            className={`min-h-[40px] rounded-md px-3.5 text-sm font-semibold ${
              tab === k
                ? "bg-[var(--indigo)] text-[var(--on-fill)]"
                : "text-[var(--ink)] hover:bg-[var(--ink)]/5"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {(tab === "disputes" || tab === "groups" || tab === "users") && (
        <div className="patch-card p-4">
          <label
            htmlFor="admin-reason"
            className="mb-1 block text-xs font-semibold text-[var(--muted)]"
          >
            Required Audit Reason (for Resolve / Standing / Dissolve actions)
          </label>
          <input
            id="admin-reason"
            type="text"
            value={reasonInput}
            onChange={(e) => setReasonInput(e.target.value)}
            placeholder="Verified bank slip / Repeated policy violation / Organizer request"
            className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
          />
        </div>
      )}

      {tab === "disputes" &&
        (disputesQuery.isLoading ? (
          <LoadingState />
        ) : (
          <div className="space-y-3">
            {(disputesQuery.data?.results ?? []).map((d) => (
              <div
                key={d.id}
                className="patch-card patch-top-crimson flex flex-wrap items-center justify-between gap-3 p-4 text-sm"
              >
                <div>
                  <div className="font-semibold">{d.reason}</div>
                  <div className="text-xs text-[var(--muted)]">
                    Opened {formatDateTime(d.created_at)} · Dispute {shortHash(d.id, 8)}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge value={d.status} />
                  {d.status === "open" && (
                    <>
                      <Button
                        variant="secondary"
                        disabled={reasonInput.trim().length < 3 || adminAction.isPending}
                        onClick={() =>
                          adminAction.mutate({
                            path: `/api/v1/admin/disputes/${d.id}/resolve/`,
                            body: { outcome: "rejected", reason: reasonInput.trim() },
                          })
                        }
                      >
                        Reject
                      </Button>
                      <Button
                        disabled={reasonInput.trim().length < 3 || adminAction.isPending}
                        onClick={() =>
                          adminAction.mutate({
                            path: `/api/v1/admin/disputes/${d.id}/resolve/`,
                            body: { outcome: "resolved", reason: reasonInput.trim() },
                          })
                        }
                      >
                        Resolve
                      </Button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        ))}

      {tab === "groups" &&
        (groupsQuery.isLoading ? (
          <LoadingState />
        ) : (
          <div className="space-y-3">
            {(groupsQuery.data?.results ?? []).map((g) => (
              <div
                key={g.id}
                className="patch-card patch-top-indigo flex flex-wrap items-center justify-between gap-3 p-4 text-sm"
              >
                <div>
                  <div className="font-semibold">
                    {g.name} ({g.member_count} × {formatBirr(g.contribution)})
                  </div>
                  <div className="text-xs text-[var(--muted)]">
                    Organizer: {g.organizer_name} ({g.organizer_phone}) · {g.payout_model}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={g.status} />
                  {g.status !== "completed" && g.status !== "dissolved" && (
                    <Button
                      variant="danger"
                      disabled={reasonInput.trim().length < 3 || adminAction.isPending}
                      onClick={() =>
                        adminAction.mutate({
                          path: `/api/v1/admin/groups/${g.id}/dissolve/`,
                          body: { reason: reasonInput.trim() },
                        })
                      }
                    >
                      Dissolve
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        ))}

      {tab === "users" &&
        (usersQuery.isLoading ? (
          <LoadingState />
        ) : (
          <div className="space-y-3">
            {(usersQuery.data?.results ?? []).map((u) => (
              <div
                key={u.id}
                className="patch-card patch-top-emerald flex flex-wrap items-center justify-between gap-3 p-4 text-sm"
              >
                <div>
                  <div className="font-semibold">
                    {u.full_name || u.phone} · {u.phone}
                  </div>
                  <div className="text-xs text-[var(--muted)]">
                    Role: {u.role} · Email: {u.email || "—"}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge value={u.standing} />
                  {(["good", "restricted", "suspended"] as const).map((st) => (
                    <Button
                      key={st}
                      variant={st === "suspended" ? "danger" : "secondary"}
                      disabled={
                        u.standing === st || reasonInput.trim().length < 3 || adminAction.isPending
                      }
                      onClick={() =>
                        adminAction.mutate({
                          path: `/api/v1/admin/users/${u.id}/standing/`,
                          body: { standing: st, reason: reasonInput.trim() },
                        })
                      }
                    >
                      Set {st}
                    </Button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        ))}

      {tab === "security" &&
        (securityQuery.isLoading ? (
          <LoadingState />
        ) : (
          <div className="patch-card overflow-x-auto p-4">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--line)] text-[var(--muted)]">
                <tr>
                  <th className="py-2 pr-3">Event</th>
                  <th className="py-2 pr-3">IP</th>
                  <th className="py-2 pr-3">Detail</th>
                  <th className="py-2">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--line)]/60">
                {(securityQuery.data?.results ?? []).map((ev) => (
                  <tr key={ev.id}>
                    <td className="py-2 pr-3 font-semibold">{ev.event_type}</td>
                    <td className="py-2 pr-3 font-mono">{ev.ip_address ?? "—"}</td>
                    <td className="py-2 pr-3 font-mono">{JSON.stringify(ev.detail)}</td>
                    <td className="py-2">{formatDateTime(ev.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

      {tab === "audit" && (
        <div className="patch-card patch-top-ochre space-y-4 p-5">
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex-1">
              <label htmlFor="anchor-head" className="mb-1 block text-xs font-semibold">
                {t("admin.expectedHead")}
              </label>
              <input
                id="anchor-head"
                type="text"
                value={expectedHead}
                onChange={(e) => setExpectedHead(e.target.value)}
                placeholder="Optional 64-char SHA-256 hex anchor"
                className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 font-mono text-xs"
              />
            </div>
            <Button onClick={() => void auditQuery.refetch()}>{t("admin.verifyChain")}</Button>
          </div>
          {auditQuery.data && (
            <dl className="grid gap-3 rounded border border-[var(--line)] bg-[var(--bg)]/45 p-4 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-xs text-[var(--muted)]">Chain integrity</dt>
                <dd className="mt-1">
                  <StatusBadge
                    value={auditQuery.data.ok ? "confirmed" : "rejected"}
                    label={auditQuery.data.ok ? "Verified OK" : "Tamper / Mismatch"}
                  />
                </dd>
              </div>
              <div>
                <dt className="text-xs text-[var(--muted)]">Total events</dt>
                <dd className="mt-1 font-semibold tabular-nums">{auditQuery.data.count}</dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs text-[var(--muted)]">Head hash</dt>
                <dd className="mt-1 break-all font-mono text-xs">{auditQuery.data.head_hash}</dd>
              </div>
            </dl>
          )}
        </div>
      )}

      {tab === "students" && (
        <div className="grid gap-6 lg:grid-cols-[0.9fr_1.2fr]">
          <form
            onSubmit={(e) => addStudent.mutate(e)}
            className="patch-card patch-top-lilac space-y-3 p-5"
          >
            <h2 className="font-display text-lg font-semibold">Add Student Record</h2>
            <input
              type="text"
              required
              placeholder="Student ID (e.g. AAU-100)"
              value={studentForm.student_id}
              onChange={(e) => setStudentForm((s) => ({ ...s, student_id: e.target.value }))}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
            <input
              type="text"
              required
              placeholder="Full name"
              value={studentForm.full_name}
              onChange={(e) => setStudentForm((s) => ({ ...s, full_name: e.target.value }))}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
            <input
              type="text"
              required
              placeholder="Institution"
              value={studentForm.institution}
              onChange={(e) => setStudentForm((s) => ({ ...s, institution: e.target.value }))}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
            <input
              type="date"
              required
              value={studentForm.enrolled_until}
              onChange={(e) => setStudentForm((s) => ({ ...s, enrolled_until: e.target.value }))}
              className="min-h-[44px] w-full rounded-md border border-[var(--line)] bg-[var(--bg)]/45 px-3 text-sm"
            />
            <Button type="submit" disabled={addStudent.isPending} className="w-full">
              Add record
            </Button>
          </form>

          <div className="patch-card space-y-2 p-5">
            {(studentsQuery.data?.results ?? []).map((st) => (
              <div
                key={st.id}
                className="flex items-center justify-between rounded border border-[var(--line)] p-2.5 text-sm"
              >
                <div>
                  <div className="font-semibold">
                    {st.student_id} · {st.full_name}
                  </div>
                  <div className="text-xs text-[var(--muted)]">{st.institution}</div>
                </div>
                <span className="text-xs tabular-nums text-[var(--muted)]">
                  {st.enrolled_until}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "overview" && <AdminOverviewPanel />}
      {tab === "commissions" && <AdminCommissionsPanel />}
      {tab === "incidents" && <AdminIncidentsPanel />}
      {tab === "compliance" && <AdminCompliancePanel />}
      {tab === "reports" && <AdminMessageReportsPanel />}
      {tab === "contacts" && (
        <section className="patch-card space-y-3 p-5">
          <h3 className="font-display text-lg font-semibold">
            Contact &amp; Complaint Submissions
          </h3>
          {contactsQuery.isLoading ? (
            <LoadingState />
          ) : (contactsQuery.data?.results.length ?? 0) === 0 ? (
            <p className="text-sm text-[var(--muted)]">No contact messages yet.</p>
          ) : (
            contactsQuery.data?.results.map((c) => (
              <article
                key={c.id}
                className="space-y-1.5 rounded-lg border border-[var(--line)] p-3.5 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{c.name}</span>
                  <StatusBadge value="due" label={c.category} />
                </div>
                <p className="text-[var(--ink)]">{c.message}</p>
                <div className="text-xs text-[var(--muted)]">
                  {[c.phone, c.email, formatDateTime(c.created_at)].filter(Boolean).join(" · ")}
                </div>
              </article>
            ))
          )}
        </section>
      )}
    </div>
  );
}
