export type UserRole =
  "member" | "admin" | "compliance" | "support" | "finance_reviewer" | "security_admin";
export type UserStanding = "good" | "restricted" | "suspended";
export type GroupStatus = "draft" | "recruiting" | "locked" | "active" | "completed" | "dissolved";
export type GroupFrequency = "weekly" | "biweekly" | "monthly";
export type PayoutModel = "rotational" | "lottery";
export type Tier = "" | "early" | "middle" | "late";
export type MembershipStatus = "pending" | "approved" | "active" | "replaced" | "removed";
export type CycleStatus = "scheduled" | "open" | "closing" | "closed";
export type ObligationStatus =
  "scheduled" | "due" | "late" | "cure" | "defaulted" | "paid" | "covered";
export type PaymentMethod = "sandbox" | "cash";
export type PaymentStatus = "pending_ack" | "confirmed" | "rejected" | "failed";
export type PayoutStatus = "pending" | "paid" | "acknowledged" | "auto_acknowledged";
export type GuarantorStatus = "pending" | "accepted" | "rejected" | "revoked";
export type DisputeStatus = "open" | "resolved" | "rejected";

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface UserProfile {
  id: string;
  phone: string;
  full_name: string;
  email: string | null;
  email_verified_at: string | null;
  birth_date: string | null;
  student_id: string | null;
  role: UserRole;
  standing: UserStanding;
  created_at: string;
}

export interface Group {
  id: string;
  name: string;
  member_count: number;
  contribution: string;
  frequency: GroupFrequency;
  payout_model: PayoutModel;
  lottery_seed: string;
  status: GroupStatus;
  student_only: boolean;
  start_date: string | null;
  organizer: string;
  is_organizer: boolean;
  invite_code: string | null;
  terms_hash: string | null;
  created_at: string;
}

export interface GroupTerms {
  version: number;
  terms_json: Record<string, unknown>;
  terms_hash: string;
  frozen_at: string | null;
}

export interface Membership {
  id: string;
  user_id: string;
  full_name: string;
  status: MembershipStatus;
  tier_request: Tier;
  tier: Tier;
  slot: number | null;
  accepted_terms_hash: string;
  accepted_at: string | null;
}

export interface Cycle {
  id: string;
  number: number;
  due_date: string;
  status: CycleStatus;
  recipient: string | null;
  recipient_name: string | null;
  recipient_slot: number | null;
  paid_count: number;
  total_count: number;
}

export interface Obligation {
  id: string;
  cycle: string;
  cycle_number: number;
  due_date: string;
  membership: string;
  member_name: string;
  amount: string;
  status: ObligationStatus;
  fee_applied: string;
  paid_at: string | null;
  extension_days: number;
  dispute_open: boolean;
}

export interface Payment {
  id: string;
  group: string;
  obligation: string;
  membership: string;
  member_name: string;
  method: PaymentMethod;
  amount: string;
  status: PaymentStatus;
  reference: string;
  ack_deadline_at: string | null;
  confirmed_at: string | null;
  created_at: string;
}

export interface LedgerEntry {
  id: string;
  cycle: string | null;
  membership: string | null;
  kind: string;
  amount: string;
  created_at: string;
}

export interface LedgerResponse {
  summary: {
    pot_balance: string;
    contributions: string;
    fees: string;
    premium_pool: string;
    member?: {
      contributed: string;
      fees: string;
      holdback_held: string;
    };
  };
  entries: LedgerEntry[];
}

export interface Payout {
  id: string;
  cycle: string;
  cycle_number: number;
  recipient: string;
  recipient_name: string;
  gross: string;
  premium: string;
  holdback: string;
  setoff: string;
  net: string;
  status: PayoutStatus;
  receipt_no: string;
  paid_at: string | null;
  acknowledged_at: string | null;
}

export interface Guarantor {
  id: string;
  group: string;
  guaranteed_membership: string;
  guaranteed_name: string;
  guarantor_user: string;
  guarantor_name: string;
  status: GuarantorStatus;
  max_liability: string;
  accepted_at: string | null;
  created_at: string;
}

export interface Notice {
  id: string;
  group: string | null;
  obligation: string | null;
  kind: string;
  title: string;
  body: string;
  read_at: string | null;
  created_at: string;
}

export interface Dispute {
  id: string;
  group: string;
  obligation: string;
  opened_by: string;
  reason: string;
  status: DisputeStatus;
  resolution_note: string;
  resolved_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface AdminGroup {
  id: string;
  name: string;
  organizer: string;
  organizer_phone: string;
  organizer_name: string;
  member_count: number;
  contribution: string;
  frequency: GroupFrequency;
  payout_model: PayoutModel;
  lottery_seed: string;
  status: GroupStatus;
  student_only: boolean;
  start_date: string | null;
  created_at: string;
}

export interface SecurityEvent {
  id: number;
  event_type: string;
  actor_id: string | null;
  ip_address: string | null;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface StudentRegistryRecord {
  id: number;
  student_id: string;
  full_name: string;
  institution: string;
  enrolled_until: string;
}

export interface AuditVerifyResponse {
  ok: boolean;
  chain_ok: boolean;
  anchor_match: boolean | null;
  first_bad_seq: number | null;
  count: number;
  head_hash: string;
}

export interface FaydaStatus {
  provider: string;
  environment: string;
  credentials_configured: boolean;
  enabled: boolean;
  simulation_allowed: boolean;
  status: string;
  production_access: string;
  user_verification: {
    status: "pending" | "verified" | "failed" | "dev_simulation";
    provider: string;
    verified_at: string | null;
    label: string;
  } | null;
}

export interface CommissionEstimate {
  period_start: string;
  period_end: string;
  eligible_contribution_count: number;
  eligible_volume: string;
  rate: string;
  estimated_commission: string;
  collection_enabled: boolean;
  note: string;
}

export interface AnnualCommissionRecord {
  id: string;
  user: string;
  user_phone: string;
  user_name: string;
  period_start: string;
  period_end: string;
  eligible_volume: string;
  rate: string;
  commission_amount: string;
  status: string;
  receipt_no: string;
  created_at: string;
}

export interface ProviderStatus {
  provider: string;
  environment: string;
  credentials_configured: boolean;
  enabled: boolean;
  status: string;
  production_access: string;
  last_webhook_at: string | null;
  note: string;
}

export interface AssistantStatus {
  provider: string;
  configured: boolean;
  status: string;
  note: string;
}

export interface GroupMessage {
  id: string;
  group: string;
  sender_id: string;
  sender_name: string;
  body: string;
  is_announcement: boolean;
  created_at: string;
}

export interface LotteryVerifyResponse {
  applicable: boolean;
  verified: boolean;
  reason?: string;
  lottery_seed?: string;
  draw_event_seq?: number | null;
  draw_event_hash?: string | null;
  member_count?: number;
  has_duplicate_slots?: boolean;
  matches_audit_record?: boolean;
  matches_seed_replay?: boolean;
}

export interface AdminOverview {
  platform: {
    total_users: number;
    active_groups: number;
    recruiting_groups: number;
    completed_groups: number;
    dissolved_groups: number;
    open_cycles: number;
    users_unverified_email: number;
    fayda_verified_users: number;
  };
  financial: {
    confirmed_payments_total: string;
    pending_payments: number;
    failed_payments: number;
    reversed_payments: number;
    pending_payouts: number;
    completed_payouts: number;
    payouts_net_total: string;
    ledger_entries_count: number;
    reconciliation_drift_groups: number;
    reconciliation_total_drift: string;
    commission_rate: string;
    commission_collection_enabled: boolean;
  };
  integrations: ProviderStatus[];
  database: {
    engine: string;
    healthy: boolean;
    error: string | null;
    append_only_triggers: string;
  };
  audit: {
    ok: boolean;
    first_bad_seq: number | null;
    count: number;
    head_hash: string;
  };
  compliance_ops: {
    open_disputes: number;
    open_incidents: number;
    open_message_reports: number;
    pending_compliance_items: number;
    security_events_count: number;
  };
}

export interface IncidentCase {
  id: string;
  case_ref: string;
  title: string;
  category: string;
  severity: "low" | "medium" | "high" | "critical";
  status: "open" | "investigating" | "escalated" | "closed";
  summary: string;
  group_id: string | null;
  subject_user_id: string | null;
  opened_by_id: string;
  resolution_note: string;
  created_at: string;
  updated_at: string;
}

export interface ComplianceItem {
  id: string;
  requirement: string;
  source: string;
  applicability: string;
  owner: string;
  status: string;
  evidence: string;
  review_date: string | null;
  next_action: string;
  updated_at: string;
}

export interface MessageReportItem {
  id: string;
  group_id: string;
  group_name: string;
  message: string;
  message_body: string;
  reason: string;
  status: string;
  resolution_note: string;
  reviewed_at: string | null;
  created_at: string;
}
