# Phase 2 Media Ingestion Specification

## 1. Import contract

Input is one or more user-selected local filesystem paths. Output is a project-managed immutable source copy, a persisted Asset record, available metadata, and optionally a thumbnail derivative.

A failed item must not corrupt other items in the same batch.

## 2. Validation stages

### Stage A — Path checks
- Path exists and is a regular file.
- Readable by current user.
- Not a directory, device, or unsupported special file.
- File size is greater than zero.
- File size does not exceed configured import limit.
- Resolve path safely for read-only source access.
- Reject paths that point into the application's own staging area if importing them would create recursion.

### Stage B — Content checks
- Extension is in the supported policy list.
- Decoder/probe confirms the actual media.
- Mismatched extension/content is rejected or clearly warned and handled only if the decoder can safely identify actual type.
- Corrupt, truncated, unsupported codec, or malformed files receive specific outcomes.
- Do not trust embedded metadata as authoritative without decoder confirmation.

### Stage C — Resource checks
- Image width/height and total pixel count are within configured bounds.
- Video duration, dimensions, stream count, and probe execution time are bounded.
- Metadata output size is bounded.
- Avoid allocating full image buffers solely to inspect metadata when header/probe APIs suffice.
- Large-file hashing/copying uses streaming chunks.

## 3. Initial configurable limits

Use centralized configuration with conservative defaults and document them. Suggested starting values, adjustable after testing:
- Maximum single source file: 2 GiB.
- Maximum image dimension: 32,768 pixels on either axis.
- Maximum image pixel count: 200 megapixels.
- Maximum video duration accepted for metadata import: 2 hours.
- FFprobe timeout: 15 seconds.
- Probe output cap: 2 MiB.
- Thumbnail bounds: 512 x 512 pixels.
- Copy/hash chunk: 1–4 MiB.

These are safety defaults, not universal media limits. Do not hard-code them across modules; expose a typed configuration object and validate it.

## 4. Import summary

Before final import, present a summary:
- accepted items count
- warnings count
- rejected items count
- exact duplicates count
- per-item original filename
- media kind and discovered metadata where available
- concise reason for warnings/rejections

Allow the user to cancel the entire import before copying begins.

For large batches, avoid rendering an unbounded dialog. Use a scrollable list and a concise summary.

## 5. Original preservation

- External source is read-only.
- Copy source bytes exactly.
- Verify source and destination size; verify SHA-256 after copy.
- Generate a unique managed destination path.
- Do not use original filename as destination path.
- Store original filename separately as metadata.
- Never overwrite an existing managed source.
- Use temporary files within the target filesystem so atomic rename is possible.
- On cancellation, remove only the current temporary file created by that import operation.
- If the app crashes, leave a recognizable staging artifact for a later recovery scan.

## 6. Duplicate policy

- Exact duplicate means same cryptographic content hash.
- Filename equality is not sufficient.
- Phase 2 default is skip exact duplicate and report the existing asset.
- Do not silently overwrite, replace, or merge.
- Duplicate detection must be scoped to the active project unless a future cross-project feature is explicitly designed.
- Race conditions: enforce uniqueness or recheck under transaction before committing.
- If a concurrent import wins the race, clean up only the current import's staged/finalized file and report duplicate.

## 7. Metadata schema

### Common
- original filename
- extension
- MIME type if reliably determined
- media kind: image/video/animated_image/unknown
- file size bytes
- SHA-256
- imported timestamp
- width and height when available
- source managed relative path
- import status
- preview status
- warnings

### Image
- width, height
- color mode
- bit depth if available
- alpha/transparency indicator
- EXIF orientation applied for preview dimensions only if correctly represented; source is not rewritten
- animated flag and frame count for GIF/WebP/TIFF if backend exposes it safely
- do not claim a color profile or DPI unless actually read

### Video
- container format
- duration in milliseconds
- width, height
- frame rate as numerator/denominator or exact rational string (avoid floating-point precision loss)
- video codec
- audio stream presence and codec if present
- frame count only if probe provides reliable value; nullable otherwise
- rotation/orientation metadata if present
- no frame extraction in this phase

Unknown values are null. Do not invent zero values for unknown metadata.

## 8. Thumbnail and preview policy

- Thumbnails are derivatives with independent lifecycle/status.
- Image thumbnail: bounded, aspect-preserving, safe decoder path.
- Transparency should be visible against a preview background but remain intact in source.
- Animated images may use first frame for thumbnail with a visible animated indicator.
- Video Phase 2 can use a neutral video tile with metadata; do not implement timeline or frame extraction.
- A failed thumbnail must not make the source asset unavailable.
- Cache key should include asset ID and thumbnail algorithm/profile version.
- Regeneration must never touch originals.

## 9. Error taxonomy

Represent errors using typed application/domain errors, with user-safe summaries and detailed logs:
- unsupported format
- invalid or corrupt media
- inaccessible source
- source changed during import
- file too large
- dimensions/pixel count exceed limit
- unsupported video codec
- FFprobe unavailable
- probe timeout
- duplicate skipped
- storage full/permission denied
- destination collision
- database persistence failure
- cancellation
- thumbnail generation failure

Do not return raw subprocess stderr directly to the UI without sanitization and truncation.

## 10. Cancellation and recovery

Cancellation points:
- before probe
- after probe
- before copy
- during chunked copy
- before finalization
- before DB transaction

Once final rename and DB commit are underway, use a short critical section to either complete or compensate. Never report cancelled while a complete asset record exists unless the state explicitly communicates successful completion after cancellation was too late.

On startup/project open:
- detect `.staging` remnants
- detect DB rows with missing original files
- detect managed originals with no DB record
- report counts and provide non-destructive recovery options
- no automatic deletion in Phase 2
