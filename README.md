# Notein Exported PDF Navigation Fix

A pair of Python utilities that fix navigation and rendering artifacts introduced
by **Notein** (and similar PDF annotation apps) when they export annotated PDFs.

Both scripts are interactive when run with no arguments, and support full CLI
usage for scripting and batch processing.   

[Notein：Handwriting Notes & PDF Android App | Play Store](https://play.google.com/store/apps/details?id=com.orion.notein.global)


***

## The Problem

When **Notein** exports an annotated PDF it silently introduces three bugs:

| # | Symptom | Root cause |
|---|---------|-----------|
| 1 | Black rectangles appear around every internal hyperlink in Adobe Acrobat | Notein adds duplicate `/Link` annotations without zeroing the `/Border` key. The PDF spec default is `[0,0,1]` — a 1-unit visible border. |
| 2 | Clicking an internal link zooms into a specific word instead of jumping to the page | Notein inlines `/XYZ zoom=1` (hardcoded 100% magnification) on every new link annotation instead of using `null` (inherit viewer zoom). |
| 3 | Internal navigation is broken in Google Drive's PDF viewer | Notein drops the `/Names/Dests` lookup table from the PDF catalog. Named destinations like `"ch01"` can no longer resolve, so the Drive viewer silently fails. The original `/Outlines` (TOC sidebar) is also replaced with a degraded copy. |


![TOC Black Border](images/README-image-1.png)


***

## Solution

This project provides a surgical fix for Notein's export logic by comparing the annotated export against the original source book to restore professional-grade navigation.

### 🩹 Fix Hyperlink Borders & Zoom Snaps
Removes the distracting black borders around hyperlinks that appear in strict renderers like **Adobe Acrobat Reader** and the native **Gnome PDF viewer** on Ubuntu. It also corrects the "zoom snap" issue: while Notein's default export forces a high-magnification zoom when clicking links (often disorienting on mobile screens), this script restores the original PDF behavior where navigation jumps to the correct page while preserving your current, comfortable zoom level.

### 🔗 Sync & Restore Navigation Structure
Notein's export process unfortunately strips the entire `/Names/Dests` lookup table, which is critical for resolving named destinations (like "Chapter 1" or "Index"). This script recovers that lost information by using the **original clean PDF** as a reference. It copies the entire navigation structure—including the Table of Contents (TOC), page labels, and named destinations—and transplants them into the Notein-exported copy, making the document fully functional again in viewers like **Google Drive**.

### 🖥️ Interactive Web UI Dashboard
A premium, web-based graphical interface that unifies both tools into a single browser dashboard. It allows you to drag-and-drop PDFs, customize processing parameters, view parsing metrics, and download repaired files visually.

> [!NOTE]
> For a detailed, low-level technical breakdown of the structural modifications made by Notein, how PDFs are organized, and a post-sync catalog verification audit, see the **[PDF Structural & Metadata Analysis Report](pdf_analysis_report.md)**.

***

## Tools

### `fix_pdf_annotations.py`

Fixes issues #1 and #2 by cleaning up annotation metadata.

- Zeros the `/Border` array (`[0,0,0]`) on every `/Link` annotation
- Removes stale `/BS` (Border Style) dictionaries that override `/Border`
- Optionally replaces `/XYZ zoom=1` destinations with `/XYZ zoom=null` (restores "inherit zoom" behavior)

### `sync_pdf_navigation.py`

Fixes issue #3 by using the **original PDF** as a source of truth to restore broken navigation.

- Transplants the full `/Names/Dests` table (named destination lookup) from the original PDF
- Transplants the original `/Outlines` (bookmark / TOC tree)
- Transplants original `/PageLabels` (e.g., Roman numerals for front matter)
- Rewrites all page indirect-references from original page objects → annotated page objects
  (both PDFs must have the same page count)

### `app.py` (Streamlit Dashboard)

An interactive, browser-based graphical user interface that unifies both scripts into a seamless, visual workflow.

- **Smart Step Reuse:** Dynamically links both steps together. Once Tab 1 processes the annotated PDF, Tab 2 automatically offers to reuse the repaired file, eliminating redundant and tedious manual uploads.
- **Live Visual Metrics:** Renders real-time metrics cards for pages scanned, hyperlink borders corrected, zoom snaps normalized, and outline/navigation objects copied, alongside expandable diagnostic detail panels.
- **Privacy-First Processing:** Runs fully locally on your machine utilizing secure, automatic temporary directory contexts.

***

## Quick Start

### 1. Prerequisites

Install [`uv`](https://docs.astral.sh/uv/getting-started/installation/) if you haven't already:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Set up the project

Install the required dependencies (including `pikepdf` and `streamlit`):

```bash
uv sync
```

### 3. Run via Web UI (Highly Recommended)

Launch the beautiful, interactive dashboard in your web browser:

```bash
uv run streamlit run app.py
```

This starts a local development server at **`http://localhost:8501`** and opens the PDF Repair dashboard automatically.

### 4. Run via Terminal (Interactive CLI)

If you prefer using the terminal, both scripts remain fully functional as guided CLIs:

```bash
# Fix black borders (and optionally the zoom snap):
uv run python fix_pdf_annotations.py

# Restore original TOC + named destinations:
uv run python sync_pdf_navigation.py
```

Both scripts walk you through the options with guided prompts. Drag-and-drop file paths work in most terminal emulators.

***

## Usage Reference

### `fix_pdf_annotations.py`

```
usage: fix_pdf_annotations [-h] [--inplace] [--fix-zoom] [--no-banner]
                            [input] [output]

positional arguments:
  input        Input PDF path
  output       Output PDF path (default: <input>.clean.pdf)

options:
  --inplace    Overwrite the input file (original saved as .bkp.pdf)
  --fix-zoom   Also fix /XYZ zoom=1 destinations (restores page-jump behaviour)
  --no-banner  Suppress the ASCII banner
```

**Examples:**

```bash
# Interactive — guided prompts
uv run python fix_pdf_annotations.py

# Fix borders only → new file
uv run python fix_pdf_annotations.py book.pdf

# Fix borders only → specific output
uv run python fix_pdf_annotations.py book.pdf book.clean.pdf

# Fix borders + zoom → specific output
uv run python fix_pdf_annotations.py book.pdf book.clean.pdf --fix-zoom

# Fix in-place (book.bkp.pdf created automatically)
uv run python fix_pdf_annotations.py book.pdf --inplace

# Fix in-place with zoom fix
uv run python fix_pdf_annotations.py book.pdf --inplace --fix-zoom

# Suppress banner (for scripting)
uv run python fix_pdf_annotations.py book.pdf book.clean.pdf --no-banner
```

***

### `sync_pdf_navigation.py`

```
usage: sync_pdf_navigation [-h] [--inplace] [--skip-outlines] [--skip-names]
                            [--no-banner] [original] [annotated] [output]

positional arguments:
  original          Original clean PDF (navigation source)
  annotated         Notein-exported / annotated PDF to fix
  output            Output path (default: <annotated>.synced.pdf)

options:
  --inplace         Overwrite the annotated file (saved as .bkp.pdf first)
  --skip-outlines   Do not copy /Outlines (TOC) — only sync /Names/Dests
  --skip-names      Do not copy /Names/Dests — only sync /Outlines (TOC)
  --no-banner       Suppress the ASCII banner
```

**Examples:**

```bash
# Interactive — guided prompts
uv run python sync_pdf_navigation.py

# Sync both TOC and named destinations → new file
uv run python sync_pdf_navigation.py original.pdf annotated.pdf

# Sync to a specific output file
uv run python sync_pdf_navigation.py original.pdf annotated.pdf synced.pdf

# Sync in-place (annotated.bkp.pdf created automatically)
uv run python sync_pdf_navigation.py original.pdf annotated.pdf --inplace

# Sync only the /Names/Dests table (skip TOC)
uv run python sync_pdf_navigation.py original.pdf annotated.pdf --skip-outlines

# Sync only the TOC (skip /Names/Dests)
uv run python sync_pdf_navigation.py original.pdf annotated.pdf --skip-names
```

***

## Recommended Workflow

After exporting from Notein, run both scripts in order:

```bash
# Step 1 — fix visible borders and zoom snap
uv run python fix_pdf_annotations.py MyBook.pdf MyBook.fixed.pdf --fix-zoom

# Step 2 — restore original TOC and named destinations
uv run python sync_pdf_navigation.py MyBook.original.pdf MyBook.fixed.pdf MyBook.final.pdf
```

Or, to do everything in-place (keeping `.bkp.pdf` backups at each step):

```bash
uv run python fix_pdf_annotations.py MyBook.pdf --inplace --fix-zoom
uv run python sync_pdf_navigation.py MyBook.original.pdf MyBook.pdf --inplace
```

***

## File Safety

Both scripts follow a **never-overwrite-silently** policy:

- `--inplace` renames the original to `filename.bkp.pdf` before writing
- Without `--inplace`, a new file is created; the input is never touched
- `.bkp.pdf` files are permanent — remove them manually when you are satisfied

***

## Technical Background & Deep Dive Analysis

If you want a thorough, low-level look at PDF binary structure, why working with PDF graphs is notoriously tough, how Notein opens and edits files under the hood, and a detailed audit of the catalog metadata restored by our scripts, please read our comprehensive deep-dive report:

👉 **[PDF Structural & Metadata Analysis Report](pdf_analysis_report.md)**

### Why `/Border` defaults to visible

The PDF specification (ISO 32000) states that if a `/Link` annotation omits
the `/Border` key, viewers must render it as `[0,0,1]` — a 1-point rectangular
border. Notein adds new link annotations without this key, so spec-compliant
renderers like Adobe Acrobat display black boxes. The fix sets `/Border` to
`[0,0,0]` and removes any `/BS` (Border Style) dictionary, which takes
precedence over `/Border` when both are present.

### Why `/XYZ zoom=1` causes word-level zoom

Internal links in the original book use *named destinations*: a string like
`"ch01"` is stored in the link, and the PDF viewer looks it up in the
`/Names/Dests` table at runtime to find the actual page and coordinates.
The named destination entries use `/XYZ null null null`, meaning "navigate to
this position but keep the viewer's current zoom and scroll position".

Notein adds a parallel duplicate annotation with a *direct* `/XYZ` destination
array where the zoom component is hardcoded to `1` (100%). It also drops the
`/Names/Dests` lookup table. The result: viewers see the direct `/XYZ zoom=1`
annotation first and snap to 100% magnification, scrolling to the precise
word coordinates. `fix_pdf_annotations.py --fix-zoom` replaces the `1` with
PDF `null`, restoring inherit-zoom behaviour.

### Why Google Drive navigation breaks

Google Drive's PDF viewer resolves internal links via the `/Names/Dests` table.
When Notein drops that table, Drive has no way to resolve named destinations
and silently ignores clicks on internal links. `sync_pdf_navigation.py`
transplants the complete `/Names/Dests` tree from the original PDF,
rewriting all page object references to point to the correct pages in the
annotated copy.

***

## Requirements

| Package | Version |
|---------|---------|
| Python  | >= 3.9  |
| pikepdf | >= 8.0  |

***

## License

MIT
