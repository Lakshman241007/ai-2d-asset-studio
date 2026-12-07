# Phase 2 Data Model & Migration Specification

## 1. Compatibility rule

Phase 1 is accepted and committed at `4c18d77`. Its current database schema is the migration starting point. Antigravity must inspect the actual `LATEST_DB_SCHEMA_VERSION`, migration registry, table definitions, and repository APIs before designing migration 3 (or the next actual version). Do not assume the next version number without inspection.

## 2. Asset entity

Use a stable internal asset ID (UUID or established project convention). The domain model must validate values and remain independent of persistence/media libraries.

Suggested fields:
- `id`
- `project_id`
- `original_filename`
- `managed_relative_path`
- `media_kind`
- `extension`
- `mime_type` nullable
- `byte_size`
- `sha256`
- `width` nullable
- `height` nullable
- `color_mode` nullable
- `has_alpha` nullable
- `duration_ms` nullable
- `frame_count` nullable
- `fps_numerator` nullable
- `fps_denominator` nullable
- `container_format` nullable
- `video_codec` nullable
- `audio_codec` nullable
- `category`
- `import_status`
- `preview_status`
- `warnings_json` (bounded and schema-validated) or normalized warning representation
- `metadata_json` (bounded, optional extension data)
- `imported_at`
- `created_at`
- `updated_at`

Avoid adding fields that are not used by Phase 2. Prefer explicit typed columns for frequently queried metadata.

## 3. Suggested enums

`MediaKind`: `image`, `animated_image`, `video`, `unknown`  
`ImportStatus`: `available`, `missing`, `failed` (failed imports generally should not persist as normal assets; use job result for rejected items)  
`PreviewStatus`: `pending`, `ready`, `failed`, `not_supported`

Keep database values stable and versioned. Do not persist enum display labels.

## 4. Repository contract

Required operations:
- create asset transactionally
- get asset by ID
- list assets for project with pagination
- search filename and supported metadata
- filter by media kind/category/status
- sort by allowlisted columns/directions
- lookup by SHA-256 within project
- update preview status
- mark missing/unavailable
- count assets

No raw SQL in UI or domain. Dynamic sort identifiers must come from an allowlist; values remain parameterized.

## 5. Migration

- Add a forward-only migration after inspecting the current latest schema.
- Preserve existing migrations and Phase 1 data.
- Foreign keys enabled on every relevant connection.
- Add indexes only for measured/query-supported needs.
- Migration must be atomic using the Phase 0.1-safe migration mechanism.
- Test fresh database and Phase 1 v2 database upgrade.
- Test rollback on migration failure.
- Test repeated open/migrate idempotency.
- Verify existing projects, settings, and Art Bible records remain intact.
- Use `LATEST_DB_SCHEMA_VERSION` dynamically in tests.

## 6. Managed filesystem layout

Recommended, subject to existing project conventions:

```text
<Project>/
  project.json
  project.sqlite
  assets/
    originals/
    thumbnails/
    previews/
    .staging/
    .recovery/
```

Store only relative managed paths in DB. Resolve paths against the trusted project root and verify containment before reading/writing. Never trust a database path blindly.

## 7. Source identity and duplicate handling

- SHA-256 computed from exact source bytes using streaming.
- Unique constraint may be scoped by `(project_id, sha256)` if policy is skip exact duplicates.
- Re-check duplicate under transaction to handle concurrent imports.
- Never use filename uniqueness as identity.
- Never overwrite an existing asset.
- Preserve source filename as metadata only.

## 8. Filesystem/DB consistency

Use a staged import saga:
1. create unique staging file
2. stream copy with cancellation checks
3. flush/close and verify
4. atomic rename into managed originals
5. DB transaction insert
6. on DB failure, compensate by removing only the just-created owned file
7. if compensation fails, log orphan and leave recovery evidence

Thumbnail generation is a separate derivative stage and does not invalidate the imported original.

## 9. JSON and schema validation

- Validate bounded JSON before decoding into domain objects.
- Reject unknown or malformed required values with typed corruption errors.
- Preserve forward compatibility where safe; do not discard unknown data without an explicit policy.
- Do not allow arbitrary absolute paths in persisted asset records.
