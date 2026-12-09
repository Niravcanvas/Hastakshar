import {
  attachPhoto,
  createIdempotencyKey,
  getPhotoUploadUrl,
  uploadPhotoToPresignedUrl,
  type Piece,
} from "@/lib/api";

export const MAX_PHOTO_BYTES = 8 * 1024 * 1024;
export const ALLOWED_PHOTO_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

export async function computeSha256Hex(blob: Blob): Promise<string> {
  const bytes =
    typeof blob.arrayBuffer === "function"
      ? await blob.arrayBuffer()
      : await new Response(blob).arrayBuffer();
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

export async function uploadPiecePhoto(pieceId: string, file: Blob): Promise<Piece> {
  const contentType = file.type && ALLOWED_PHOTO_TYPES.has(file.type) ? file.type : "image/jpeg";
  if (file.size <= 0 || file.size > MAX_PHOTO_BYTES) {
    throw new Error("Photo must be under 8 MiB.");
  }
  const sha256 = await computeSha256Hex(file);
  const { upload_url, photo_key } = await getPhotoUploadUrl(
    pieceId,
    {
      content_type: contentType,
      sha256,
      bytes: file.size,
    },
    createIdempotencyKey()
  );

  await uploadPhotoToPresignedUrl(upload_url, file, contentType);

  return attachPhoto(
    pieceId,
    {
      photo_key,
      sha256,
    },
    createIdempotencyKey()
  );
}
