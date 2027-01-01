# Orca Discbound Notebook Studio v2.2.0

Turn any idea, client logo, or AI prompt into a ready-to-sell 3D-printed notebook in 60 seconds — complete with 4-color AMS covers, curved names, matching discs, Wire-O, or Spiral bindings, and 0 open edges.

![Orca Discbound Notebook Studio v2.2.0 Hero](https://raw.githubusercontent.com/hdonin/orca-discbound-notebook-studio/main/img/banner1.png)

## New in v2.3 — Cutout Covers, Smart Auto-Bridges & Foil Backing Preview

![Cutout Covers & Auto-Bridges](img/banner6_cutout_v230.jpg)

- **Smart Auto-Bridges (`1.2–4.0 mm`):** Automatically detects floating islands inside cutout letters (`0`, `A`, `O`, `B`, `D`) and AI artwork, welding them cleanly to the cover frame so any system font prints cleanly in Cutout mode.
- **Per-Element Cutout Mode:** Cut out **Everything**, **Text Only**, or **Pattern/Art Only** (keeping raised cover text on an automatic solid pad).
- **5 Gradient Cutout Patterns + Direction:** Triangle Gradient, Hexagon Gradient, Diamond Gradient, Halftone Dots Gradient, and Faceted Geo Lattice with Left-to-Right, Top-to-Bottom, Diagonal, and Radial flow.
- **Backing Sheet / Metallic Foil Preview:** Preview Metallic Gold, Rose Gold, Pink Heart Plaid, Holographic, Kraft, Ivory, or custom `#HEX` sheets behind your cutouts in 2D and 3D Assembled Notebook views.

## Why Makers & Print Shops Love This Plugin

If you have ever tried to make a personalized notebook cover in CAD, you know the pain: tracing artwork by hand, fighting non-manifold SVG extrusions, lining up disc or Wire-O holes that never quite match real paper refills, and spending 2 hours per custom order.

**Orca Discbound Notebook Studio** removes every bit of that friction. Open it inside OrcaSlicer, type an AI prompt or drop a client's PNG, pick a font from your PC, match the discs to the artwork, and export a watertight, multi-color `.3MF` ready to slice on the first click.

![Turn $2 of PLA Into $25–$45 Personalized Stationery](https://raw.githubusercontent.com/hdonin/orca-discbound-notebook-studio/main/img/banner4.png)

### Built to Put Real Money in Your Pocket
Personalized stationery sells 12 months a year — back-to-school planners, teacher gifts, recipe binders, sketchbook covers, wedding guestbooks, and branded corporate notebooks.

- **High Margin, Low Filament:** A full A5 or Medium discbound cover + matching 3D discs uses roughly **\$2–\$3 of PLA** and routinely sells for **\$25–\$45** personalized on Etsy, Instagram, local craft fairs, or B2B gift orders.
- **60-Second Personalization:** Search **every font installed on your computer** (no 250-font limit!) or drop any `.TTF`/`.OTF`, curve the customer's name with automatic **Auto-Halo**, and adjust placement live on the 2D canvas.
- **Batch Cover Production (`1× / 2× / 4×`):** Fill your build plate in one click with up to 4 independent multi-color cover assemblies + matching discs in a single `.3MF`.
- **2-Piece Support-Free Snap Discs:** Print flat, two-tone snap-together discs with zero overhang sagging, zero supports to peel, and tunable snap tolerance.
- **1-Click Fit Test:** Print a 5-minute 2-slot + 1-disc tolerance coupon before committing to a full build plate — zero wasted filament.

---

## Built-In Multi-AI Cover Studio (6 AI Providers — Including Free!)

No graphic designer? No Illustrator subscription? Just describe what your customer wants and let the built-in **✨ AI Cover Studio** generate clean, flat, 3D-printable artwork in seconds.

![Built-In Multi-AI Cover Studio](https://raw.githubusercontent.com/hdonin/orca-discbound-notebook-studio/main/img/banner2.png)

- **6 Real Image AI Providers in One Native Key Vault:**
  - **Cloudflare Workers AI (`FLUX.1-schnell`) — Recommended Free Default:** ~170–230 free high-res covers per day (10,000 Neurons/day free tier, no credit card required).
  - **Pollinations.ai** (`gen.pollinations.ai` with API key)
  - **Google Gemini Image**
  - **OpenAI Image**
  - **Hugging Face** (`FLUX.1-schnell` / `FLUX.1-dev`)
  - **Local Ollama / Image API** (100% private local generation)
- **Tuned Specifically for 3D Printing:** Switch between **`🎨 4-Color AMS Flat`** and **`⚫ 2-Color B&W`** presets — zero muddy gradients, zero fake 3D book mockups, and a **`✏️ Custom Prompt (Freeform)`** mode when you want full creative control.
- **Never Lose a Great Cover:** Configure an **AI Covers Auto-Save Folder** in OrcaSlicer's Plugin Settings (or click **`💾 PNG`** anytime) to keep every generated cover in high resolution.

---

## Drop Any Image. Match Any Refill Paper.

Whether your customer sends a floral illustration, a pet portrait, or a company logo, the upgraded **340px High-Res Vectorizer** with interior-pixel K-means and 3×3 despeckling turns it into crisp, printable multi-color layers (up to **16 filament colors**).

![Image to 3D and 5 Binding Systems](https://raw.githubusercontent.com/hdonin/orca-discbound-notebook-studio/main/img/banner3.png)

- **5 Binding Systems + Custom Pitch:** Discbound (`25.4 mm` 1" universal + **Custom Pitch `5–32 mm`**), Wire-O 2:1, Wire-O 3:1, Spiral 4:1 & 6 mm, and 6-Ring Binder.
- **Real Paper Overhang Presets:** Includes **ISO A5+ (`158×226 mm`)** and **ISO A6+ (`115×164 mm`)** with true `+5 mm` protective overhang, plus Medium, Letter, Half-Letter, Happy Planner, and Top-Bound A6/A7 notepads.
- **Left, Right & Top Binding Edges:** Effortlessly build standard notebooks, left-handed / RTL journals, or top-bound pocket notepads.
- **Elastic Closure Slots:** Add classic Moleskine-style back-cover or dual-cover elastic band slots (`5–16 mm`).
- **Thin-Line Fix (`< 0.4 mm`):** Fine strokes and delicate details are automatically detected and thickened so your `0.4 mm` nozzle never skips a line.

---

## Engineered for OrcaSlicer 2.5+ (Zero Headaches)

![Clean Meshes and Printer-Preserving .3MF](https://raw.githubusercontent.com/hdonin/orca-discbound-notebook-studio/main/img/banner5.png)

- **0 Open Edges Guaranteed:** Every cover, hole, text inlay, and 2-piece disc is built with watertight Manifold3D booleans and verified live before you export.
- **100% Printer-Preserving `.3MF`:** Exports clean multi-color assemblies without ever overwriting your OrcaSlicer printer, bed, or filament profiles.
- **5 Print Techniques:** Face-Down Flush (glass-smooth PEI finish for AMS/CFS/MMU), Smart Outline 3D Relief, Tactile Embossed, Debossed, and Single-Extruder Layer Swap (with exact layer-height swap guide).
- **Direct `#HEX` Disc Color Matching:** Paste any `#HEX` color from your cover's detected palette straight into your Disc Color and Dual-Sided Inlay Color.
- **Full 7-Language Interface:** English, Português, Español, Deutsch, Français, 中文, and 日本語 — with Light & Dark themes and optional custom export folder.

---

## Support SevenLabs 3D

If **Orca Discbound Notebook Studio** saves you hours in CAD or helps you sell custom 3D-printed notebooks, consider supporting ongoing free updates:

[![Support SevenLabs 3D on Ko-fi](https://img.shields.io/badge/Support%20on-Ko--fi-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/sevenlabs3d)

