import { ApiError, createIdempotencyKey, request, type ApiRequestOptions } from "./client";
import {
  AdminAgentTraceResponseSchema,
  AdminApprovalSchema,
  AdminArtisanSchema,
  AdminOverviewSchema,
  ArtisanSchema,
  ComparablesImportResponseSchema,
  HealthResponseSchema,
  InquirySchema,
  MarketBandResponseSchema,
  OrderSchema,
  OtpRequestResponseSchema,
  OtpVerifyResponseSchema,
  paginatedSchema,
  PhotoSignedUrlResponseSchema,
  PieceSchema,
  ProposalSchema,
  ProvenanceKeyResponseSchema,
  PublicCheckoutResponseSchema,
  PublicCheckoutVerifyResponseSchema,
  PublicInquiryResponseSchema,
  PublicPieceSchema,
  PublicStoryResponseSchema,
  ReadyzResponseSchema,
  TurnResponseSchema,
  UploadUrlResponseSchema,
  type AdminAgentTraceResponse,
  type AdminApproval,
  type AdminArtisan,
  type AdminOverview,
  type Artisan,
  type ComparablesImportResponse,
  type HealthResponse,
  type Inquiry,
  type MarketBandResponse,
  type Order,
  type OtpRequestResponse,
  type OtpVerifyResponse,
  type Paginated,
  type PhotoSignedUrlResponse,
  type Piece,
  type Proposal,
  type ProvenanceKeyResponse,
  type PublicCheckoutResponse,
  type PublicCheckoutVerifyResponse,
  type PublicInquiryResponse,
  type PublicPiece,
  type PublicStoryResponse,
  type ReadyzResponse,
  type TurnResponse,
  type UploadUrlResponse,
} from "./schemas";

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

// Auth
export function requestOtp(phone: string): Promise<OtpRequestResponse> {
  return request("/auth/otp/request", {
    method: "POST",
    auth: false,
    skipAuthRedirect: true,
    body: { phone },
    schema: OtpRequestResponseSchema,
  });
}

export function verifyOtp(challengeId: string, code: string): Promise<OtpVerifyResponse> {
  return request("/auth/otp/verify", {
    method: "POST",
    auth: false,
    skipAuthRedirect: true,
    body: { challenge_id: challengeId, code },
    schema: OtpVerifyResponseSchema,
  });
}

export function demoLogin(phone: string): Promise<OtpVerifyResponse> {
  return request("/auth/demo-login", {
    method: "POST",
    auth: false,
    skipAuthRedirect: true,
    body: { phone },
    schema: OtpVerifyResponseSchema,
  });
}

export function logout(): Promise<void> {
  return request<void>("/auth/logout", {
    method: "POST",
    skipAuthRedirect: true,
  });
}

// Artisan
export function getMe(): Promise<Artisan> {
  return request("/me", {
    method: "GET",
    schema: ArtisanSchema,
  });
}

export interface UpdateMePatch {
  name_native?: string | null;
  name_en?: string | null;
  locale?: string;
  village?: string | null;
  cluster?: string | null;
  cluster_native?: string | null;
  craft?: string | null;
  looms?: number;
  days_per_piece_default?: number;
  wage_rate_inr_hr?: string;
}

export function updateMe(patch: UpdateMePatch): Promise<Artisan> {
  return request("/me", {
    method: "PATCH",
    body: patch,
    schema: ArtisanSchema,
  });
}

// Pieces
export function listPieces(params?: {
  stage?: string;
  limit?: number;
  cursor?: string;
}): Promise<Paginated<Piece>> {
  const qs = buildQuery({
    stage: params?.stage,
    limit: params?.limit,
    cursor: params?.cursor,
  });
  return request(`/pieces${qs}`, {
    method: "GET",
    schema: paginatedSchema(PieceSchema),
  });
}

export function createPiece(
  body?: { title?: string },
  idempotencyKey: string = createIdempotencyKey()
): Promise<Piece> {
  return request("/pieces", {
    method: "POST",
    body: body ?? {},
    idempotencyKey,
    schema: PieceSchema,
  });
}

export function getPiece(id: string): Promise<Piece> {
  return request(`/pieces/${encodeURIComponent(id)}`, {
    method: "GET",
    schema: PieceSchema,
  });
}

export interface UpdatePiecePatch {
  title?: string | null;
  attributes?: Record<string, unknown>;
  story_native?: string | null;
  story_en?: string | null;
  craft_terms?: string[];
  cost_inputs?: Record<string, unknown>;
}

export function updatePiece(id: string, patch: UpdatePiecePatch): Promise<Piece> {
  return request(`/pieces/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: patch,
    schema: PieceSchema,
  });
}

export function getPhotoUploadUrl(
  pieceId: string,
  body: { content_type: string; sha256: string; bytes: number },
  idempotencyKey: string = createIdempotencyKey()
): Promise<UploadUrlResponse> {
  return request(`/pieces/${encodeURIComponent(pieceId)}/photos/upload-url`, {
    method: "POST",
    body,
    idempotencyKey,
    schema: UploadUrlResponseSchema,
  });
}

export async function uploadPhotoToPresignedUrl(
  uploadUrl: string,
  file: Blob,
  contentType: string
): Promise<void> {
  const response = await fetch(uploadUrl, {
    method: "PUT",
    headers: {
      "Content-Type": contentType,
    },
    body: file,
  });
  if (!response.ok) {
    throw new ApiError(
      `Storage upload failed with status ${response.status}`,
      response.status,
      "upload_failed"
    );
  }
}

export function attachPhoto(
  pieceId: string,
  body: { photo_key: string; sha256: string },
  idempotencyKey: string = createIdempotencyKey()
): Promise<Piece> {
  return request(`/pieces/${encodeURIComponent(pieceId)}/photos`, {
    method: "POST",
    body,
    idempotencyKey,
    schema: PieceSchema,
  });
}

export function getPhotoSignedUrl(
  pieceId: string,
  photoKey: string
): Promise<PhotoSignedUrlResponse> {
  const encodedKey = photoKey.split("/").map(encodeURIComponent).join("/");
  return request(
    `/pieces/${encodeURIComponent(pieceId)}/photos/${encodedKey}/url`,
    {
      method: "GET",
      schema: PhotoSignedUrlResponseSchema,
    }
  );
}

// Turn & Proposals
function audioExtensionForMime(mimeType: string): string {
  const lower = mimeType.toLowerCase();
  if (lower.includes("ogg")) return "ogg";
  if (lower.includes("mp4") || lower.includes("m4a")) return "mp4";
  if (lower.includes("wav")) return "wav";
  return "webm";
}

export function postAudioTurn(params: {
  audio: Blob;
  pieceId?: string;
  lang?: string;
  channel?: "pwa";
  idempotencyKey?: string;
}): Promise<TurnResponse> {
  const formData = new FormData();
  const audioBlob = params.audio.type
    ? params.audio
    : new Blob([params.audio], { type: "audio/webm" });
  const ext = audioExtensionForMime(audioBlob.type);
  formData.append("audio", audioBlob, `turn.${ext}`);
  formData.append("channel", params.channel ?? "pwa");
  if (params.pieceId) {
    formData.append("piece_id", params.pieceId);
  }
  if (params.lang) {
    formData.append("lang", params.lang);
  }
  return request("/turn", {
    method: "POST",
    body: formData,
    timeoutMs: 25_000,
    idempotencyKey: params.idempotencyKey ?? createIdempotencyKey(),
    schema: TurnResponseSchema,
  });
}

export function postTextTurn(params: {
  text: string;
  pieceId?: string;
  lang?: string;
  channel?: "pwa";
  idempotencyKey?: string;
}): Promise<TurnResponse> {
  return request("/turn", {
    method: "POST",
    body: {
      text: params.text,
      channel: params.channel ?? "pwa",
      ...(params.pieceId ? { piece_id: params.pieceId } : {}),
      ...(params.lang ? { lang: params.lang } : {}),
    },
    timeoutMs: 25_000,
    idempotencyKey: params.idempotencyKey ?? createIdempotencyKey(),
    schema: TurnResponseSchema,
  });
}

export function postButtonDecision(params: {
  proposalId: string;
  decision: "HAAN" | "NA";
  idempotencyKey?: string;
}): Promise<TurnResponse> {
  return request("/turn", {
    method: "POST",
    body: {
      channel: "button",
      proposal_id: params.proposalId,
      decision: params.decision,
    },
    idempotencyKey: params.idempotencyKey ?? createIdempotencyKey(),
    schema: TurnResponseSchema,
  });
}

export async function getPendingProposal(): Promise<Proposal | null> {
  try {
    return await request("/proposals/pending", {
      method: "GET",
      schema: ProposalSchema,
    });
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      return null;
    }
    throw err;
  }
}

export function getProposal(id: string): Promise<Proposal> {
  return request(`/proposals/${encodeURIComponent(id)}`, {
    method: "GET",
    schema: ProposalSchema,
  });
}

// Market
export function getMarketBand(params: {
  craft?: string;
  material?: string;
  size?: string;
}): Promise<MarketBandResponse> {
  const qs = buildQuery({
    craft: params.craft,
    material: params.material,
    size: params.size,
  });
  return request(`/market/band${qs}`, {
    method: "GET",
    schema: MarketBandResponseSchema,
  });
}

// Inquiries and orders
export function createPublicInquiry(
  body: {
    piece_id: string;
    buyer_name: string;
    buyer_contact: string;
    qty: number;
    offered_unit_price_inr: string;
    requested_days: number;
  },
  idempotencyKey: string = createIdempotencyKey()
): Promise<PublicInquiryResponse> {
  return request("/public/inquiries", {
    method: "POST",
    auth: false,
    skipAuthRedirect: true,
    body,
    idempotencyKey,
    schema: PublicInquiryResponseSchema,
  });
}

export function listInquiries(params?: {
  limit?: number;
  cursor?: string;
}): Promise<Paginated<Inquiry>> {
  const qs = buildQuery({
    limit: params?.limit,
    cursor: params?.cursor,
  });
  return request(`/inquiries${qs}`, {
    method: "GET",
    schema: paginatedSchema(InquirySchema),
  });
}

export function getInquiry(id: string): Promise<Inquiry> {
  return request(`/inquiries/${encodeURIComponent(id)}`, {
    method: "GET",
    schema: InquirySchema,
  });
}

export function createPublicCheckout(
  body: {
    piece_id: string;
    buyer_name: string;
    buyer_contact: string;
  },
  idempotencyKey: string = createIdempotencyKey()
): Promise<PublicCheckoutResponse> {
  return request("/public/checkout", {
    method: "POST",
    auth: false,
    skipAuthRedirect: true,
    body,
    idempotencyKey,
    schema: PublicCheckoutResponseSchema,
  });
}

export function verifyPublicCheckout(
  body: {
    razorpay_order_id: string;
    razorpay_payment_id: string;
    razorpay_signature: string;
  },
  idempotencyKey: string = createIdempotencyKey()
): Promise<PublicCheckoutVerifyResponse> {
  return request("/public/checkout/verify", {
    method: "POST",
    auth: false,
    skipAuthRedirect: true,
    body,
    idempotencyKey,
    schema: PublicCheckoutVerifyResponseSchema,
  });
}

export function requestOrderAcceptance(
  orderId: string,
  idempotencyKey: string = createIdempotencyKey()
): Promise<Proposal> {
  return request(`/orders/${encodeURIComponent(orderId)}/request-acceptance`, {
    method: "POST",
    idempotencyKey,
    schema: ProposalSchema,
  });
}

export function listOrders(params?: {
  status?: string;
  limit?: number;
  cursor?: string;
}): Promise<Paginated<Order>> {
  const qs = buildQuery({
    status: params?.status,
    limit: params?.limit,
    cursor: params?.cursor,
  });
  return request(`/orders${qs}`, {
    method: "GET",
    schema: paginatedSchema(OrderSchema),
  });
}

export function advanceOrder(
  orderId: string,
  to: "ACCEPTED" | "DISPATCHED" | "DELIVERED",
  idempotencyKey: string = createIdempotencyKey()
): Promise<Order> {
  return request(`/orders/${encodeURIComponent(orderId)}/advance`, {
    method: "POST",
    body: { to },
    idempotencyKey,
    schema: OrderSchema,
  });
}

// Public
export function listPublicPieces(
  params?: { craft?: string; cluster?: string; q?: string; cursor?: string; limit?: number },
  init?: Omit<ApiRequestOptions, "method" | "body" | "schema">
): Promise<Paginated<PublicPiece>> {
  const qs = buildQuery({
    craft: params?.craft,
    cluster: params?.cluster,
    q: params?.q,
    cursor: params?.cursor,
    limit: params?.limit,
  });
  return request(`/public/pieces${qs}`, {
    method: "GET",
    auth: false,
    skipAuthRedirect: true,
    cache: "no-store",
    ...init,
    schema: paginatedSchema(PublicPieceSchema),
  });
}

export function getPublicPiece(
  id: string,
  init?: Omit<ApiRequestOptions, "method" | "body" | "schema">
): Promise<PublicPiece> {
  return request(`/public/pieces/${encodeURIComponent(id)}`, {
    method: "GET",
    auth: false,
    skipAuthRedirect: true,
    cache: "no-store",
    ...init,
    schema: PublicPieceSchema,
  });
}

export function getPublicStory(
  id: string,
  init?: Omit<ApiRequestOptions, "method" | "body" | "schema">
): Promise<PublicStoryResponse> {
  return request(`/public/story/${encodeURIComponent(id)}`, {
    method: "GET",
    auth: false,
    skipAuthRedirect: true,
    cache: "no-store",
    ...init,
    schema: PublicStoryResponseSchema,
  });
}

export function getProvenanceKey(
  init?: Omit<ApiRequestOptions, "method" | "body" | "schema">
): Promise<ProvenanceKeyResponse> {
  return request("/public/provenance/key", {
    method: "GET",
    auth: false,
    skipAuthRedirect: true,
    ...init,
    schema: ProvenanceKeyResponseSchema,
  });
}

// Admin
export function getAdminOverview(params?: { hide_fixtures?: boolean }): Promise<AdminOverview> {
  const qs = buildQuery({ hide_fixtures: params?.hide_fixtures });
  return request(`/admin/overview${qs}`, {
    method: "GET",
    schema: AdminOverviewSchema,
  });
}

export function listAdminApprovals(params?: {
  limit?: number;
  cursor?: string;
  hide_fixtures?: boolean;
}): Promise<Paginated<AdminApproval>> {
  const qs = buildQuery({
    limit: params?.limit,
    cursor: params?.cursor,
    hide_fixtures: params?.hide_fixtures,
  });
  return request(`/admin/approvals${qs}`, {
    method: "GET",
    schema: paginatedSchema(AdminApprovalSchema),
  });
}

export function getAdminAgentTrace(
  params?: string | { turnId?: string; limit?: number; cursor?: string }
): Promise<AdminAgentTraceResponse> {
  const opts = typeof params === "string" ? { turnId: params } : params;
  const qs = buildQuery({
    turn_id: opts?.turnId,
    limit: opts?.limit,
    cursor: opts?.cursor,
  });
  return request(`/admin/agent-trace${qs}`, {
    method: "GET",
    schema: AdminAgentTraceResponseSchema,
  });
}

export function listAdminArtisans(params?: {
  limit?: number;
  cursor?: string;
  hide_fixtures?: boolean;
}): Promise<Paginated<AdminArtisan>> {
  const qs = buildQuery({
    limit: params?.limit,
    cursor: params?.cursor,
    hide_fixtures: params?.hide_fixtures,
  });
  return request(`/admin/artisans${qs}`, {
    method: "GET",
    schema: paginatedSchema(AdminArtisanSchema),
  });
}

export function importComparables(
  csvFile: Blob | File,
  idempotencyKey: string = createIdempotencyKey()
): Promise<ComparablesImportResponse> {
  const formData = new FormData();
  formData.append("file", csvFile, csvFile instanceof File ? csvFile.name : "comparables.csv");
  return request("/admin/comparables/import", {
    method: "POST",
    body: formData,
    idempotencyKey,
    schema: ComparablesImportResponseSchema,
  });
}

// Health
export function getHealthz(): Promise<HealthResponse> {
  return request("/healthz", {
    method: "GET",
    prefix: "root",
    auth: false,
    skipAuthRedirect: true,
    schema: HealthResponseSchema,
  });
}

export function getReadyz(): Promise<ReadyzResponse> {
  return request("/readyz", {
    method: "GET",
    prefix: "root",
    auth: false,
    skipAuthRedirect: true,
    schema: ReadyzResponseSchema,
  });
}
