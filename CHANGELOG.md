# Changelog

## v2.3.0 (2027-01-01)

### New Features
- **Smart Auto-Bridges for Cutout Covers:** Automatically detects disconnected floating islands (such as the centers of `0`, `A`, `O`, `B`, `D`, `8`, or AI artwork interiors) and connects them cleanly to the cover frame with adjustable bridge width (`1.2–4.0 mm`) — use any installed system font or AI cover design in Cutout mode with zero loose pieces.
- **Per-Element Cutout Mode ("Hole" Toggle):** Independently choose whether to cut out **Everything (Art + Text)**, **Text Only** (keeping your pattern or artwork solid), or **Pattern/Art Only** (with an automatic solid landing pad so your cover title pops cleanly in raised relief).
- **4 New Parametric Gradient Cutout Patterns + Gradient Direction:** Expanded Cutout patterns with **Hexagon Cutout Gradient**, **Diamond Cutout Gradient**, **Halftone Dots Gradient**, and **Faceted Geo Lattice**, plus configurable gradient direction (**Left to Right**, **Top to Bottom**, **Diagonal**, and **Radial Center**).
- **Backing Sheet & Metallic Foil Preview (Visual Only):** Preview how your cutout cover looks over **Metallic Gold Foil**, **Metallic Rose Gold**, **Pink Heart Plaid**, **Holographic Iridescent**, **Kraft Paper**, **Ivory Paper**, or any custom `#HEX` first page in both the 2D Mockup and 3D Assembled Notebook view (never alters your exported `.3MF` or `.STL`).
- **2 New 1-Click Cutout Recipes & 7-Language Parity:** Added **2027 Cutout** (white cover + pink plaid backing + elastic slots + auto-bridges) and **Gold Geo Cutout** (navy cover + diagonal triangle gradient + gold foil backing), fully translated across all 7 languages.

## v2.2.0 (2026-12-31)

### New Features
- **Built-In Multi-AI Cover Studio:** Generate flat, 3D-printable 4-color AMS or 2-color B&W notebook covers directly inside OrcaSlicer using 6 image AI providers — **Cloudflare Workers AI (`FLUX.1-schnell`, free daily tier)**, **Pollinations.ai**, **Google Gemini Image**, **OpenAI Image**, **Hugging Face**, and **Local Ollama** — managed in OrcaSlicer's native Plugin Configuration panel.
- **Custom Prompt Mode & PNG Auto-Save:** Added a freeform **Custom Prompt** preset, an optional **AI Covers Auto-Save Folder** in Plugin Settings, and a 1-click **Save PNG** button right in the cover toolbar.
- **2-Piece Support-Free Snap-Together Discs:** Print flat, two-tone discs with zero supports and adjustable snap tolerance.
- **ISO A5+ & ISO A6+ Overhang Presets:** Added true +5 mm protective paper overhang presets (`158×226 mm` and `115×164 mm`), Spiral 6 mm spacing, and **Custom Pitch Holes (`5–32 mm`)**.
- **Elastic Closure Slots:** Add back-cover or dual-cover elastic band slots (`5–16 mm`).
- **Thin-Line Protection (`< 0.4 mm` Fix):** Detect and thicken ultra-fine artwork strokes so a 0.4 mm nozzle prints every detail cleanly.
- **Direct `#HEX` Disc Color Controls:** Always-visible Disc Color and Dual-Sided Inlay Color controls with direct `#HEX` paste boxes in every art mode.
- **Unlimited System Fonts with Live Search:** Removed the 250-font limit and added instant search across all installed fonts on your system.
- **3 New Built-In Patterns & Cutout Stencil Mode:** Added Triangle Gradient, Bold Floral, and Math Chalk patterns plus peek-through Cutout mode.

### Improvements & Fixes
- **Sharper Image Vectorizer:** Upgraded resolution and color separation with despeckling and automatic B&W vs. 4-color detection for cleaner, faster multi-color covers with 0 open edges.
- **Smooth Interactive Image Adjust & Stability:** Fixed drag-to-pan and mouse-wheel zoom in **Adjust Image** mode, added 1-click cover text deletion (`Delete` / `Backspace` or trash icon), and prevented overlapping preview builds while dragging sliders.
- **Light & Dark Theme Contrast:** Fixed dropdown and checkbox label visibility in Light Mode.
- **Complete 7-Language Localization:** Reached 100% translation parity across English, Portuguese, Spanish, German, French, Chinese, and Japanese.

## v2.1.0 (2026-12-27)
- Added Left, Right (RTL / Left-Handed), and Top binding edge support plus A6/A7 top-bound notepad presets.
- Added Scalloped Heart and Stamp medallion frames, Assembled 3D Notebook View, and Batch Cover Production (`1× / 2× / 4×`).

## v2.0.0 (2026-12-24)
- Full Image-to-3D cover studio (up to 16 colors), WebGL 3D preview, SVG 2D editor, curved text, custom discs, 5 binding systems, 5 print modes, and printer-preserving `.3MF` export.
