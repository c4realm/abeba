export type UserRole = "member" | "admin";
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
