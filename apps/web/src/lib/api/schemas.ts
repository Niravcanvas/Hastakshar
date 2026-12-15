import { z } from "zod";

export const MoneySchema = z.union([z.string(), z.number().transform((v) => String(v))]);

export const ErrorEnvelopeSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    details: z.unknown().optional(),
  }),
});
export type ErrorEnvelope = z.infer<typeof ErrorEnvelopeSchema>;

export const OtpRequestResponseSchema = z.object({
  challenge_id: z.string(),
  expires_in: z.number(),
  mock: z.boolean().optional().default(false),
});
export type OtpRequestResponse = z.infer<typeof OtpRequestResponseSchema>;

export const ArtisanSchema = z.object({
  id: z.string(),
  phone_masked: z.string(),
  name_native: z.string().nullable().optional().default(null),
  name_en: z.string().nullable().optional().default(null),
  locale: z.string().default("hi-IN"),
  village: z.string().nullable().optional().default(null),
  cluster: z.string().nullable().optional().default(null),
  cluster_native: z.string().nullable().optional().default(null),
  craft: z.string().nullable().optional().default(null),
  looms: z.number().nullable().optional().default(null),
  days_per_piece_default: z.number().nullable().optional().default(null),
  wage_rate_inr_hr: MoneySchema.nullable().optional().default(null),
  onboarded: z.boolean(),
});
export type Artisan = z.infer<typeof ArtisanSchema>;

export const OtpVerifyResponseSchema = z.object({
  session_token: z.string(),
  expires_at: z.string(),
  artisan: ArtisanSchema,
  is_new: z.boolean(),
});
export type OtpVerifyResponse = z.infer<typeof OtpVerifyResponseSchema>;

export const BandSchema = z.object({
  min: MoneySchema,
  median: MoneySchema,
  p90: MoneySchema,
  n: z.number(),
});
export type Band = z.infer<typeof BandSchema>;

export const NullableBandSchema = z.preprocess((val) => {
  if (val === null || val === undefined) return null;
  if (typeof val === "object" && Object.keys(val as object).length === 0) return null;
  return val;
}, BandSchema.nullable());

export const ClaimSchema = z.object({
  attribute: z.string(),
  value: z.string(),
  evidence: z.array(z.string()).optional().default([]),
});
export type Claim = z.infer<typeof ClaimSchema>;

export const PiecePhotoSchema = z.object({
  key: z.string(),
  sha256: z.string(),
  bytes: z.number().nullable().optional(),
  url: z.string().nullable().optional(),
});
export type PiecePhoto = z.infer<typeof PiecePhotoSchema>;

export const PieceStageSchema = z.enum([
  "DRAFT",
  "PHOTOS_OK",
  "STORY_OK",
  "LISTING_OK",
  "PRICED",
  "APPROVED",
  "PUBLISHED",
  "SOLD",
]);
export type PieceStage = z.infer<typeof PieceStageSchema>;

export const PieceSchema = z.object({
  id: z.string(),
  stage: z.string(),
  title: z.string().nullable().optional().default(null),
  attributes: z.record(z.string(), z.unknown()).optional().default({}),
  claims: z.array(ClaimSchema).optional().default([]),
  truth_lock_passed: z.boolean().default(false),
  photos: z.array(PiecePhotoSchema).optional().default([]),
  story_native: z.string().nullable().optional().default(null),
  story_en: z.string().nullable().optional().default(null),
  craft_terms: z.array(z.string()).optional().default([]),
  cost_floor_inr: MoneySchema.nullable().optional().default(null),
  market_band: NullableBandSchema.optional().default(null),
  price_inr: MoneySchema.nullable().optional().default(null),
  created_at: z.string().nullable().optional().default(null),
  updated_at: z.string().nullable().optional().default(null),
});
export type Piece = z.infer<typeof PieceSchema>;

export const ApprovalRecordSchema = z.object({
  id: z.string(),
  proposal_id: z.string().optional(),
  payload_hash: z.string(),
  decision: z.string(),
  utterance_native: z.string().nullable().optional(),
  audio_key: z.string().nullable().optional(),
  channel: z.string(),
  created_at: z.string(),
});
export type ApprovalRecord = z.infer<typeof ApprovalRecordSchema>;

export const ProposalSchema = z.object({
  id: z.string(),
  kind: z.string(),
  spoken_summary: z.string(),
  payload: z.record(z.string(), z.unknown()),
  payload_hash: z.string(),
  status: z.string(),
  expires_at: z.string().nullable().optional().default(null),
  piece_id: z.string().nullable().optional(),
  inquiry_id: z.string().nullable().optional(),
  created_at: z.string().optional(),
  decided_at: z.string().nullable().optional(),
  approvals: z.array(ApprovalRecordSchema).optional(),
});
export type Proposal = z.infer<typeof ProposalSchema>;

export const TranscriptSchema = z.object({
  text_native: z.string(),
  lang: z.string(),
  confidence: z.number().nullable().optional().default(null),
});
export type Transcript = z.infer<typeof TranscriptSchema>;

export const TurnReplySchema = z.object({
  text_native: z.string().nullable().optional().default(null),
  text_en: z.string(),
  audio_url: z.string().nullable().optional().default(null),
  lang: z.string(),
});
export type TurnReply = z.infer<typeof TurnReplySchema>;

export const TurnNeedsSchema = z.enum(["repeat", "photo_retake", "type_instead"]);
export type TurnNeeds = z.infer<typeof TurnNeedsSchema>;

export const TurnResponseSchema = z.object({
  turn_id: z.string(),
  transcript: TranscriptSchema.nullable().optional().default(null),
  reply: TurnReplySchema,
  proposal: ProposalSchema.nullable().optional().default(null),
  piece: PieceSchema.nullable().optional().default(null),
  needs: TurnNeedsSchema.nullable().optional().default(null),
  degraded: z.array(z.string()).optional().default([]),
});
export type TurnResponse = z.infer<typeof TurnResponseSchema>;

export const UploadUrlResponseSchema = z.object({
  upload_url: z.string(),
  photo_key: z.string(),
  expires_in: z.number(),
});
export type UploadUrlResponse = z.infer<typeof UploadUrlResponseSchema>;

export const PhotoSignedUrlResponseSchema = z
  .union([
    z.object({ url: z.string(), expires_in: z.number().optional() }),
    z.object({ signed_url: z.string(), expires_in: z.number().optional() }),
  ])
  .transform((val) => ({
    url: "url" in val ? val.url : val.signed_url,
    expires_in: val.expires_in,
  }));
export type PhotoSignedUrlResponse = z.infer<typeof PhotoSignedUrlResponseSchema>;

export const MarketBandResponseSchema = z.object({
  band: NullableBandSchema,
  n: z.number(),
  sources: z.array(
    z.object({
      source: z.string(),
      observed_at: z.string().nullable().optional().default(null),
    })
  ),
});
export type MarketBandResponse = z.infer<typeof MarketBandResponseSchema>;

export const PublicMakerSchema = z.object({
  id: z.string().optional(),
  name_native: z.string().nullable().optional(),
  name_en: z.string().nullable().optional(),
  name: z.string().nullable().optional(),
  cluster: z.string().nullable().optional(),
  cluster_native: z.string().nullable().optional(),
  village: z.string().nullable().optional(),
  craft: z.string().nullable().optional(),
  locale: z.string().nullable().optional(),
});
export type PublicMaker = z.infer<typeof PublicMakerSchema>;

export const PublicPieceSchema = PieceSchema.omit({
  cost_floor_inr: true,
  market_band: true,
}).extend({
  maker: PublicMakerSchema.nullable().optional(),
  maker_name: z.string().nullable().optional(),
  cluster: z.string().nullable().optional(),
  cluster_native: z.string().nullable().optional(),
  craft: z.string().nullable().optional(),
  photo_urls: z.array(z.string()).optional(),
});
export type PublicPiece = z.infer<typeof PublicPieceSchema>;

export const ProvenanceSchema = z.object({
  record: z.record(z.string(), z.unknown()),
  signature: z.string(),
  key_id: z.string(),
  verified: z.boolean(),
});
export type Provenance = z.infer<typeof ProvenanceSchema>;

export const PublicStoryResponseSchema = z.object({
  piece: PublicPieceSchema,
  maker: PublicMakerSchema,
  provenance: ProvenanceSchema,
});
export type PublicStoryResponse = z.infer<typeof PublicStoryResponseSchema>;

export const ProvenanceKeyResponseSchema = z.object({
  key_id: z.string(),
  public_key: z.string(),
});
export type ProvenanceKeyResponse = z.infer<typeof ProvenanceKeyResponseSchema>;

export const PublicInquiryResponseSchema = z.object({
  id: z.string(),
  piece_id: z.string().optional(),
  status: z.string().optional(),
  created_at: z.string().optional(),
});
export type PublicInquiryResponse = z.infer<typeof PublicInquiryResponseSchema>;

export const PublicCheckoutResponseSchema = z.object({
  razorpay_order_id: z.string(),
  key_id: z.string(),
  amount_inr: MoneySchema,
  amount_paise: z.number().optional(),
  currency: z.string().optional().default("INR"),
  mock: z.boolean(),
  test_mode: z.boolean(),
});
export type PublicCheckoutResponse = z.infer<typeof PublicCheckoutResponseSchema>;

export const PublicCheckoutVerifyResponseSchema = z.object({
  verified: z.boolean(),
  order_id: z.string(),
  razorpay_order_id: z.string(),
  razorpay_payment_id: z.string(),
  amount_inr: MoneySchema,
  status: z.string(),
  test_mode: z.boolean().optional().default(true),
});
export type PublicCheckoutVerifyResponse = z.infer<typeof PublicCheckoutVerifyResponseSchema>;

export const InquirySchema = z.object({
  id: z.string(),
  piece_id: z.string(),
  buyer: z.string(),
  qty: z.number(),
  offered_price_inr: MoneySchema,
  requested_days: z.number(),
  capacity_audit: z.record(z.string(), z.unknown()).optional().default({}),
  counter_offer: z.record(z.string(), z.unknown()).nullable().optional().default(null),
  status: z.string(),
  created_at: z.string(),
  updated_at: z.string().optional(),
});
export type Inquiry = z.infer<typeof InquirySchema>;

export const OrderSchema = z.object({
  id: z.string(),
  piece_id: z.string(),
  buyer: z.string(),
  amount_inr: MoneySchema,
  channel: z.string(),
  status: z.string(),
  piece_title: z.string().nullable().optional(),
  created_at: z.string(),
  updated_at: z.string().optional(),
});
export type Order = z.infer<typeof OrderSchema>;

export const AdminOverviewSchema = z.object({
  proposals_total: z.number(),
  proposals_approved_before_execution: z.number(),
  executions_without_matching_haan: z.number(),
  below_floor_blocked: z.number(),
  median_reply_ms: z.number().nullable().optional().default(null),
  fixtures_hidden: z.boolean().optional().default(false),
});
export type AdminOverview = z.infer<typeof AdminOverviewSchema>;

export const AdminApprovalSchema = z
  .object({
    id: z.string(),
    proposal_id: z.string(),
    artisan_id: z.string().optional(),
    artisan_name: z.string().nullable().optional(),
    phone_masked: z.string().optional(),
    piece_id: z.string().nullable().optional(),
    piece_title: z.string().nullable().optional(),
    kind: z.string().nullable().optional(),
    proposal_kind: z.string().nullable().optional(),
    payload: z.record(z.string(), z.unknown()).optional(),
    payload_hash: z.string(),
    proposal_status: z.string().nullable().optional(),
    spoken_summary: z.string().nullable().optional(),
    proposal_summary: z.string().nullable().optional(),
    decision: z.string(),
    utterance_native: z.string().nullable().optional(),
    utterance_lang: z.string().nullable().optional(),
    channel: z.string(),
    created_at: z.string(),
  })
  .transform((val) => ({
    ...val,
    kind: val.kind ?? val.proposal_kind ?? null,
    proposal_kind: val.proposal_kind ?? val.kind ?? null,
    spoken_summary: val.spoken_summary ?? val.proposal_summary ?? null,
    proposal_summary: val.proposal_summary ?? val.spoken_summary ?? null,
  }));
export type AdminApproval = z.infer<typeof AdminApprovalSchema>;

export const AdminAgentTraceEventSchema = z
  .object({
    id: z.string().optional(),
    artisan_id: z.string().optional(),
    session_id: z.string().nullable().optional(),
    piece_id: z.string().nullable().optional(),
    turn_id: z.string().optional(),
    agent_name: z.string(),
    step: z.string().nullable().optional(),
    latency_ms: z.number().nullable().optional().default(null),
    tokens: z.number().nullable().optional(),
    provider: z.string().nullable().optional(),
    ok: z.boolean().optional(),
    metadata: z.record(z.string(), z.unknown()).optional().default({}),
    created_at: z.string().optional(),
  })
  .transform((val) => {
    const meta = val.metadata ?? {};
    return {
      ...val,
      turn_id: val.turn_id ?? (typeof meta.turn_id === "string" ? meta.turn_id : undefined),
      step: val.step ?? (typeof meta.step === "string" ? meta.step : null),
      provider: val.provider ?? (typeof meta.provider === "string" ? meta.provider : null),
      ok: val.ok ?? (typeof meta.ok === "boolean" ? meta.ok : undefined),
    };
  });
export type AdminAgentTraceEvent = z.infer<typeof AdminAgentTraceEventSchema>;

export const AdminAgentTraceResponseSchema = z
  .union([
    z.object({
      turn_id: z.string().nullable().optional(),
      events: z.array(AdminAgentTraceEventSchema),
      next_cursor: z.string().nullable().optional().default(null),
    }),
    z.object({
      turn_id: z.string().nullable().optional(),
      items: z.array(AdminAgentTraceEventSchema),
      next_cursor: z.string().nullable().optional().default(null),
    }),
    z.array(AdminAgentTraceEventSchema),
  ])
  .transform((val) => {
    if (Array.isArray(val)) return { turn_id: null, events: val, next_cursor: null };
    if ("events" in val) {
      return {
        turn_id: val.turn_id ?? null,
        events: val.events,
        next_cursor: val.next_cursor ?? null,
      };
    }
    return {
      turn_id: val.turn_id ?? null,
      events: val.items,
      next_cursor: val.next_cursor ?? null,
    };
  });
export type AdminAgentTraceResponse = z.infer<typeof AdminAgentTraceResponseSchema>;

export const AdminArtisanSchema = z.object({
  id: z.string(),
  phone_masked: z.string().optional(),
  name_native: z.string().nullable().optional().default(null),
  name_en: z.string().nullable().optional().default(null),
  village: z.string().nullable().optional().default(null),
  cluster: z.string().nullable().optional().default(null),
  cluster_native: z.string().nullable().optional().default(null),
  craft: z.string().nullable().optional().default(null),
  locale: z.string().default("hi-IN"),
  looms: z.number().optional(),
  wage_rate_inr_hr: MoneySchema.optional(),
  onboarded: z.boolean().optional(),
  is_fixture: z.boolean().optional(),
  approved_count: z.number().optional(),
  pieces_count: z.number().optional(),
  published_count: z.number().optional(),
  created_at: z.string().optional(),
});
export type AdminArtisan = z.infer<typeof AdminArtisanSchema>;

export const ComparablesImportResponseSchema = z.object({
  imported: z.number(),
  rejected: z.array(
    z.object({
      row: z.number(),
      reason: z.string(),
    })
  ),
});
export type ComparablesImportResponse = z.infer<typeof ComparablesImportResponseSchema>;

export const HealthResponseSchema = z.object({
  status: z.string(),
});
export type HealthResponse = z.infer<typeof HealthResponseSchema>;

export const ReadyzResponseSchema = z.object({
  status: z.string(),
  checks: z.record(z.string(), z.string()).optional().default({}),
});
export type ReadyzResponse = z.infer<typeof ReadyzResponseSchema>;

export interface Paginated<T> {
  items: T[];
  next_cursor: string | null;
}

export function paginatedSchema<T extends z.ZodTypeAny>(itemSchema: T) {
  return z
    .union([
      z.object({
        items: z.array(itemSchema),
        next_cursor: z.string().nullable().optional().default(null),
      }),
      z.array(itemSchema),
    ])
    .transform((val): Paginated<z.infer<T>> => {
      if (Array.isArray(val)) {
        return { items: val, next_cursor: null };
      }
      return { items: val.items, next_cursor: val.next_cursor ?? null };
    });
}
