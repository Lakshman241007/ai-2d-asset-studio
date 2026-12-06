# Technical Decisions and Constraints

## Accepted decisions

| Decision | Selection | Reason |
|---|---|---|
| Product form | Standalone desktop app | Direct local file access and processing |
| Initial OS | Windows 10/11 64-bit | First delivery target |
| IDE | Google Antigravity | User-selected development environment |
| Language | Python | Image/video ecosystem and rapid iteration |
| UI | PySide6 | Mature native desktop UI framework |
| Image processing | Pillow + OpenCV | Raster operations and computer vision |
| Video processing | FFmpeg | Reliable media probing and extraction |
| Database | SQLite | Local-first project persistence |
| Tests | pytest | Core logic verification |
| Architecture | Modular monolith | Simpler to build and maintain initially |

## Google Flow integration constraint

Do not assume Google Flow exposes a public API for full project control, generation orchestration, or UI automation. Phase 3 should support user-driven import of downloaded images/videos and relevant metadata. API-based generation should use officially documented Google developer APIs and remain separate from Flow-specific assumptions.

Never:
- Scrape private Flow endpoints.
- Automate login or bypass access controls.
- Store Google credentials in source code.
- Claim direct Flow integration when only file import is implemented.

## Image-processing constraints

- Keep source files immutable.
- Never silently remove frames.
- Never silently change a user's chosen art style.
- Avoid a universal resize/filter policy.
- Keep alpha handling explicit.
- Make heuristic visual checks reviewable.
- Maintain provenance from output to source.

## Roblox constraints

Roblox is one export target, not the application's only target. Validate current Roblox image, asset upload, UI, and runtime limitations during the Roblox export phase. Do not hard-code undocumented platform assumptions into the core domain.

## Dependencies

Pin dependencies and document setup. Verify actual package compatibility in the target environment. Do not invent versions or assume FFmpeg is installed; detect it and provide a clear setup message.

## Change control

Any change to architecture, storage schema, project format, or provider integration must:
1. Explain why it is needed.
2. Identify affected modules.
3. Include migration or compatibility considerations.
4. Add or update tests.
5. Update relevant documentation.
