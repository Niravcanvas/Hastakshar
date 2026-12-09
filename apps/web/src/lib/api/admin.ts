import { z } from "zod";
import { ApiError, createIdempotencyKey, request } from "./client";
import {
  AdminArtisanSchema,
  AdminOverviewSchema,
  MoneySchema,
  paginatedSchema,
  type AdminAgentTraceEvent,
  type AdminAgentTraceResponse,
  type AdminApproval,
  type AdminArtisan,
  type AdminOverview,
  type ComparablesImportResponse,
  type Paginated,
  type ReadyzResponse,
} from "./schemas";
import {
  getAdminAgentTrace,
  getAdminOverview,
  getReadyz,
  importComparables,
  listAdminApprovals,
  listAdminArtisans,
} from "./endpoints";

export {
  ApiError,
  createIdempotencyKey,
  getAdminAgentTrace,
  getAdminOverview,
  getReadyz,
  importComparables,
  listAdminApprovals,
  listAdminArtisans,
  type AdminAgentTraceEvent,
  type AdminAgentTraceResponse,
  type AdminApproval,
  type AdminArtisan,
  type AdminOverview,
  type ComparablesImportResponse,
  type Paginated,
  type ReadyzResponse,
};

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

// Extended Overview (C1 Dashboard) — optional new fields alongside existing AdminOverview
export const AdminStageCountSchema = z.object({
  stage: z.string(),
  label: z.string().optional(),
  count: z.number(),
});

export const AdminWaitingProposalSchema = z.object({
  id: z.string().optional(),
  artisan_id: z.string().optional(),
  artisan_name: z.string().nullable().optional(),
  summary: z.string(),
  waiting_label: z.string().nullable().optional(),
  created_at: z.string().optional(),
});

export const AdminAttentionItemSchema = z.object({
  label: z.string(),
  detail: z.string(),
  href: z.string().optional(),
});

export const AdminStepTimingSchema = z.object({
  step: z.string(),
  median_ms: z.number(),
});

export const AdminCommerceSummarySchema = z.object({
  orders_pending: z.number().optional(),
  dispatched: z.number().optional(),
  story_card_scans_7d: z.number().optional(),
});

export const AdminDashboardOverviewSchema = AdminOverviewSchema.extend({
  truth_lock_held: z.number().optional(),
  stages: z.array(AdminStageCountSchema).optional(),
  waiting_answers: z.array(AdminWaitingProposalSchema).optional(),
  needs_attention: z.array(AdminAttentionItemSchema).optional(),
  step_times_ms: z.array(AdminStepTimingSchema).optional(),
  commerce: AdminCommerceSummarySchema.optional(),
});
export type AdminDashboardOverview = z.infer<typeof AdminDashboardOverviewSchema>;

export function getAdminDashboardOverview(params?: {
  hide_fixtures?: boolean;
}): Promise<AdminDashboardOverview> {
  const qs = buildQuery({ hide_fixtures: params?.hide_fixtures });
  return request(`/admin/overview${qs}`, {
    method: "GET",
    schema: AdminDashboardOverviewSchema,
  });
}

// C3 Artisan detail: GET /admin/artisans/{id}
export const AdminArtisanActivitySchema = z.object({
  id: z.string().optional(),
  time: z.string(),
  summary: z.string(),
});

export const AdminArtisanPieceRowSchema = z.object({
  id: z.string(),
  title: z.string().nullable().optional(),
  stage: z.string(),
  price_inr: MoneySchema.nullable().optional(),
});

export const AdminArtisanDetailSchema = AdminArtisanSchema.extend({
  days_per_piece_default: z.number().nullable().optional(),
  proposals_answered: z.number().optional(),
  proposals_total: z.number().optional(),
  orders_count: z.number().optional(),
  card_scans_count: z.number().optional(),
  recent_activity: z.array(AdminArtisanActivitySchema).optional().default([]),
  pieces: z.array(AdminArtisanPieceRowSchema).optional().default([]),
});
export type AdminArtisanDetail = z.infer<typeof AdminArtisanDetailSchema>;

export function getAdminArtisan(id: string): Promise<AdminArtisanDetail> {
  return request(`/admin/artisans/${encodeURIComponent(id)}`, {
    method: "GET",
    schema: AdminArtisanDetailSchema,
  });
}

// C4 Pieces: GET /admin/pieces
export const AdminPieceRowSchema = z.object({
  id: z.string(),
  title: z.string().nullable().optional(),
  artisan_id: z.string().optional(),
  artisan_name: z.string().nullable().optional(),
  stage: z.string(),
  truth_lock_passed: z.boolean().nullable().optional(),
  truth_lock_status: z.string().nullable().optional(),
  cost_floor_inr: MoneySchema.nullable().optional(),
  price_inr: MoneySchema.nullable().optional(),
  updated_at: z.string().nullable().optional(),
});
export type AdminPieceRow = z.infer<typeof AdminPieceRowSchema>;

export function listAdminPieces(params?: {
  stage?: string;
  q?: string;
  limit?: number;
  cursor?: string;
  hide_fixtures?: boolean;
}): Promise<Paginated<AdminPieceRow>> {
  const qs = buildQuery({
    stage: params?.stage,
    q: params?.q,
    limit: params?.limit,
    cursor: params?.cursor,
    hide_fixtures: params?.hide_fixtures,
  });
  return request(`/admin/pieces${qs}`, {
    method: "GET",
    schema: paginatedSchema(AdminPieceRowSchema),
  });
}

// C5 Piece detail: GET /admin/pieces/{id}
export const AdminPieceClaimSchema = z.object({
  attribute: z.string(),
  value: z.string(),
  evidence_label: z.string().nullable().optional(),
  evidence: z.array(z.string()).optional().default([]),
  listed: z.boolean().optional(),
});

export const AdminPieceProposalHistorySchema = z.object({
  id: z.string().optional(),
  time: z.string(),
  terms: z.string(),
  answer: z.string(),
});

export const AdminPieceDetailSchema = z.object({
  id: z.string(),
  title: z.string().nullable().optional(),
  artisan_id: z.string().optional(),
  artisan_name: z.string().nullable().optional(),
  stage: z.string(),
  truth_lock_passed: z.boolean().optional(),
  claims: z.array(AdminPieceClaimSchema).optional().default([]),
  story_native: z.string().nullable().optional(),
  story_en: z.string().nullable().optional(),
  craft_terms: z.array(z.string()).optional().default([]),
  photos_count: z.number().optional(),
  photos: z
    .array(
      z.object({
        key: z.string(),
        sha256: z.string(),
        passed_quality: z.boolean().optional(),
      })
    )
    .optional()
    .default([]),
  material_inr: MoneySchema.nullable().optional(),
  labour_detail: z.string().nullable().optional(),
  labour_inr: MoneySchema.nullable().optional(),
  overheads_inr: MoneySchema.nullable().optional(),
  cost_floor_inr: MoneySchema.nullable().optional(),
  market_band: z
    .object({
      min: MoneySchema,
      p90: MoneySchema,
      n: z.number(),
    })
    .nullable()
    .optional(),
  price_inr: MoneySchema.nullable().optional(),
  proposal_history: z.array(AdminPieceProposalHistorySchema).optional().default([]),
  provenance_record: z
    .object({
      signed: z.boolean().optional(),
      key_id: z.string().nullable().optional(),
      signed_at: z.string().nullable().optional(),
      summary: z.string().nullable().optional(),
    })
    .nullable()
    .optional(),
});
export type AdminPieceDetail = z.infer<typeof AdminPieceDetailSchema>;

export function getAdminPiece(id: string): Promise<AdminPieceDetail> {
  return request(`/admin/pieces/${encodeURIComponent(id)}`, {
    method: "GET",
    schema: AdminPieceDetailSchema,
  });
}

// C6 Truth-Lock: GET /admin/claims?evidence=none
export const AdminHeldClaimSchema = z.object({
  id: z.string().optional(),
  piece_id: z.string(),
  piece_title: z.string().nullable().optional(),
  artisan_id: z.string().optional(),
  artisan_name: z.string().nullable().optional(),
  attribute: z.string(),
  value: z.string(),
  reason: z.string().nullable().optional(),
  created_at: z.string().nullable().optional(),
});
export type AdminHeldClaim = z.infer<typeof AdminHeldClaimSchema>;

export const AdminClaimsResponseSchema = z.object({
  pieces_held: z.number().optional(),
  claims_without_evidence: z.number().optional(),
  published_with_unsupported: z.number().optional(),
  items: z.array(AdminHeldClaimSchema),
  next_cursor: z.string().nullable().optional().default(null),
});
export type AdminClaimsResponse = z.infer<typeof AdminClaimsResponseSchema>;

export function listAdminHeldClaims(params?: {
  limit?: number;
  cursor?: string;
}): Promise<AdminClaimsResponse> {
  const qs = buildQuery({
    evidence: "none",
    limit: params?.limit,
    cursor: params?.cursor,
  });
  return request(`/admin/claims${qs}`, {
    method: "GET",
    schema: AdminClaimsResponseSchema,
  });
}

// C7 Provenance: GET /admin/provenance
export const AdminProvenanceRecordSchema = z.object({
  piece_id: z.string(),
  piece_title: z.string().nullable().optional(),
  artisan_name: z.string().nullable().optional(),
  signed_at: z.string().nullable().optional(),
  key_id: z.string(),
  check_status: z.string(),
  scans: z.number().nullable().optional(),
});
export type AdminProvenanceRecord = z.infer<typeof AdminProvenanceRecordSchema>;

export const AdminProvenanceResponseSchema = z.object({
  items: z.array(AdminProvenanceRecordSchema),
  signing_key: z
    .object({
      active_key_id: z.string().nullable().optional(),
      algorithm: z.string().nullable().optional(),
      public_key_path: z.string().nullable().optional(),
    })
    .nullable()
    .optional(),
  scans_last_4_days: z
    .array(z.object({ day: z.string(), count: z.number() }))
    .optional()
    .default([]),
  next_cursor: z.string().nullable().optional().default(null),
});
export type AdminProvenanceResponse = z.infer<typeof AdminProvenanceResponseSchema>;

export function getAdminProvenance(params?: {
  limit?: number;
  cursor?: string;
}): Promise<AdminProvenanceResponse> {
  const qs = buildQuery({ limit: params?.limit, cursor: params?.cursor });
  return request(`/admin/provenance${qs}`, {
    method: "GET",
    schema: AdminProvenanceResponseSchema,
  });
}

// C8 Orders: GET /admin/orders
export const AdminOrderRowSchema = z.object({
  id: z.string(),
  piece_id: z.string().optional(),
  piece_title: z.string().nullable().optional(),
  artisan_name: z.string().nullable().optional(),
  buyer_masked: z.string().nullable().optional(),
  buyer: z.string().nullable().optional(),
  amount_inr: MoneySchema,
  channel: z.string(),
  status: z.string(),
  updated_at: z.string().nullable().optional(),
  created_at: z.string().nullable().optional(),
});
export type AdminOrderRow = z.infer<typeof AdminOrderRowSchema>;

export function listAdminOrders(params?: {
  status?: string;
  q?: string;
  limit?: number;
  cursor?: string;
}): Promise<Paginated<AdminOrderRow>> {
  const qs = buildQuery({
    status: params?.status,
    q: params?.q,
    limit: params?.limit,
    cursor: params?.cursor,
  });
  return request(`/admin/orders${qs}`, {
    method: "GET",
    schema: paginatedSchema(AdminOrderRowSchema),
  });
}

// C9 Bulk requests: GET /admin/inquiries
export const AdminInquiryRowSchema = z.object({
  id: z.string(),
  buyer_name: z.string(),
  piece_id: z.string().optional(),
  piece_title: z.string().nullable().optional(),
  qty: z.number(),
  offered_unit_price_inr: MoneySchema,
  requested_days: z.number(),
  status: z.string(),
  looms: z.number().nullable().optional(),
  days_per_piece: z.number().nullable().optional(),
  can_make_in_days: z.number().nullable().optional(),
  days_needed_for_qty: z.number().nullable().optional(),
  cost_floor_inr: MoneySchema.nullable().optional(),
  bulk_minimum_inr: MoneySchema.nullable().optional(),
  counter_qty: z.number().nullable().optional(),
  counter_unit_price_inr: MoneySchema.nullable().optional(),
  counter_days: z.number().nullable().optional(),
  maker_answer: z.string().nullable().optional(),
  created_at: z.string().nullable().optional(),
});
export type AdminInquiryRow = z.infer<typeof AdminInquiryRowSchema>;

export function listAdminInquiries(params?: {
  status?: string;
  limit?: number;
  cursor?: string;
}): Promise<Paginated<AdminInquiryRow>> {
  const qs = buildQuery({
    status: params?.status,
    limit: params?.limit,
    cursor: params?.cursor,
  });
  return request(`/admin/inquiries${qs}`, {
    method: "GET",
    schema: paginatedSchema(AdminInquiryRowSchema),
  });
}

// C10 Comparables: GET /admin/comparables
export const AdminComparableRowSchema = z.object({
  id: z.string().optional(),
  craft: z.string(),
  material: z.string().nullable().optional(),
  size: z.string().nullable().optional(),
  price_inr: MoneySchema,
  source: z.string(),
  source_url: z.string().nullable().optional(),
  observed_at: z.string().nullable().optional(),
});
export type AdminComparableRow = z.infer<typeof AdminComparableRowSchema>;

export const AdminComparablesResponseSchema = z.object({
  items: z.array(AdminComparableRowSchema),
  coverage: z
    .array(z.object({ craft: z.string(), count: z.number() }))
    .optional()
    .default([]),
  next_cursor: z.string().nullable().optional().default(null),
});
export type AdminComparablesResponse = z.infer<typeof AdminComparablesResponseSchema>;

export function listAdminComparables(params?: {
  craft?: string;
  q?: string;
  limit?: number;
  cursor?: string;
}): Promise<AdminComparablesResponse> {
  const qs = buildQuery({
    craft: params?.craft,
    q: params?.q,
    limit: params?.limit,
    cursor: params?.cursor,
  });
  return request(`/admin/comparables${qs}`, {
    method: "GET",
    schema: AdminComparablesResponseSchema,
  });
}

// C11 Wage table: GET /admin/wages, PUT /admin/wages
export const AdminWageRowSchema = z.object({
  state: z.string(),
  rate_inr_hr: MoneySchema.nullable().optional(),
  source: z.string().nullable().optional(),
  observed_on: z.string().nullable().optional(),
});
export type AdminWageRow = z.infer<typeof AdminWageRowSchema>;

export function listAdminWages(): Promise<Paginated<AdminWageRow>> {
  return request("/admin/wages", {
    method: "GET",
    schema: paginatedSchema(AdminWageRowSchema),
  });
}

export function upsertAdminWage(
  body: {
    state: string;
    rate_inr_hr: string;
    source: string;
    observed_on: string;
  },
  idempotencyKey: string = createIdempotencyKey()
): Promise<AdminWageRow> {
  return request("/admin/wages", {
    method: "PUT",
    body,
    idempotencyKey,
    schema: AdminWageRowSchema,
  });
}

// C15 Settings: GET /admin/settings
export const AdminSettingsResponseSchema = z.object({
  environment: z.string().nullable().optional(),
  demo_otp: z.boolean().nullable().optional(),
  payments_mode: z.string().nullable().optional(),
  ondc_mode: z.string().nullable().optional(),
  bulk_minimum_multiplier: z.string().nullable().optional(),
  proposal_ttl_hours: z.number().nullable().optional(),
  max_recording_seconds: z.number().nullable().optional(),
  admin_phones_masked: z.array(z.string()).optional().default([]),
  fixtures_hidden: z.boolean().optional().default(false),
});
export type AdminSettingsResponse = z.infer<typeof AdminSettingsResponseSchema>;

export function getAdminSettings(): Promise<AdminSettingsResponse> {
  return request("/admin/settings", {
    method: "GET",
    schema: AdminSettingsResponseSchema,
  });
}
