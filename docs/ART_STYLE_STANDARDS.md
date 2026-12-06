# Art Style and Perspective Standards

## 1. Independent dimensions

The product must never hard-code one global art style or camera. Every project and asset can select:

1. Art style.
2. Perspective/projection.
3. Asset category.
4. Resolution and canvas profile.
5. Animation profile.
6. Export target.

## 2. Style profiles

### Modern HD Pixel Art
- Crisp, intentional pixel clusters.
- Consistent pixel density.
- Controlled palette and readable silhouette.
- No unintended blur or resampling artifacts.
- Nearest-neighbor scaling for integer enlargement.
- Transparent PNG source where appropriate.
- Pixel-level cleanup may be manual or assisted.

### Retro Pixel Art
- Deliberately limited resolution and palette.
- Clear cluster structure.
- Nearest-neighbor scaling.
- Avoid automatic smoothing.

### Hand-painted 2D
- Preserve brushwork, gradients, texture, and soft edges.
- Do not force pixel quantization.
- Use suitable high-quality resampling.
- Maintain alpha quality.

### Cartoon / Stylized
- Strong silhouette and controlled outline.
- Consistent proportions and color language.
- Preserve intended smooth edges and shape language.

### Anime-inspired
- Preserve line art, cel shading, and intentional highlights.
- Avoid accidental detail loss during resizing.
- Character consistency requires reference-assisted review.

### Dark Fantasy Illustration
- Preserve lighting, atmosphere, material detail, and contrast.
- Avoid aggressive palette reduction.
- Ensure gameplay-scale readability.

### Vector-like 2D
- Preserve clean contours and transparent edges.
- Use suitable rasterization/downsampling.
- Avoid pixel-art-specific filters unless requested.

## 3. Perspective profiles

### Isometric
Define projection convention, visible faces, directional views, ground plane, and sprite anchor. Do not assume every isometric game uses the same angle.

### Top-down
Define whether the view is strict overhead or tilted top-down. Establish direction naming and ground anchor.

### Side-scroller
Define facing direction, baseline/feet anchor, and whether opposite-facing sprites are mirrored or separately authored. Do not mirror asymmetrical equipment without review.

### Front / Side / Back / Three-quarter
Treat each as a view-specific asset variant with shared identity references and consistency review.

## 4. Canvas profiles

Do not force every asset into one universal canvas size.

Recommended configurable starting profiles:
- Character frame: 256 × 256.
- Small effect: 128 × 128.
- Large effect: 512 × 512.
- Building: per-building bounds and padding.
- Terrain tile: project grid-defined dimensions.
- UI icon: per-interface scale profile.

These are initial presets only. Users must be able to define custom dimensions.

## 5. Animation standards

- FPS is configurable per clip.
- A 6 FPS profile may be provided as a starting preset for the user's pixel-art workflow.
- Preserve per-frame duration where timing differs.
- Define loop behavior explicitly.
- Use consistent pivots and anchors.
- Preview at actual playback speed and at gameplay display size.

## 6. Reference consistency

For each asset, store approved master references. Generation prompts and review tools should reuse them. Compare silhouette, color palette, equipment, proportions, and orientation. Automated comparisons are advisory; final approval belongs to the user.
