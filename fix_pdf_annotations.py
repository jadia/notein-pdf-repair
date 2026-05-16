#!/usr/bin/env python3
"""
fix_pdf_annotations.py
======================
Fixes two annotation-related export artifacts introduced by Notein (and similar
annotation apps) when they export an annotated PDF:

  ISSUE 1 — Visible black rectangles around internal hyperlinks
  ─────────────────────────────────────────────────────────────
  Root cause:
    The PDF spec says a Link annotation's /Border array defaults to [0,0,1] —
    meaning a 1-unit-wide border is drawn unless explicitly zeroed. Notein
    duplicates every existing link annotation with a *new* copy that omits the
    /Border key, so Adobe Acrobat and other strict renderers draw black boxes
    around every internal cross-reference link.

  Fix applied:
    For every /Link annotation, set /Border to [0,0,0] and delete any /BS
    (Border Style) dictionary. The /BS dict takes precedence over /Border when
    both are present, so leaving a stale /BS would silently override the fix.

  ISSUE 2 — Internal links zoom into a specific word instead of showing the page
  ──────────────────────────────────────────────────────────────────────────────
  Root cause (confirmed by comparing all three file generations):

    ORIGINAL book PDF:
      • Has a /Names/Dests lookup table in the PDF catalog.
      • Every internal link stores a *named* destination string, e.g. "ch01".
      • Named destinations resolve via the lookup table to:
            [page_ref, /XYZ, None, y_coord, None]
        The None values mean "inherit current x-position and zoom level",
        so clicking a link just navigates to the page at your current zoom.

    Notein exported PDF:
      • Drops the /Names/Dests lookup table entirely.
      • Adds a *second* parallel duplicate annotation for every internal link
        where the destination is an inlined /XYZ array with explicit zoom=1:
            [page_ref, /XYZ, 0, y_coord, 1]
        zoom=1 forces 100% zoom and scrolls to the exact word — the
        "zooming into a word" behaviour you see.

  Fix applied:
    For every /GoTo destination array of the form [page_ref, /XYZ, x, y, zoom]
    where zoom is a real number (not PDF null), replace zoom with pikepdf.Null().
    This restores "inherit current zoom" behaviour. A new pikepdf.Array is
    constructed (rather than mutating in-place) because pikepdf does not always
    propagate in-place mutations on nested arrays back into the object graph.

Supports two usage modes:
  • Interactive  — run with no arguments; guided prompts + drag-and-drop input
  • CLI          — pass arguments directly for scripting / batch use

Usage (interactive):
    uv run python fix_pdf_annotations.py

Usage (CLI):
    uv run python fix_pdf_annotations.py input.pdf
    uv run python fix_pdf_annotations.py input.pdf output.pdf
    uv run python fix_pdf_annotations.py input.pdf --inplace
    uv run python fix_pdf_annotations.py input.pdf --inplace --fix-zoom
    uv run python fix_pdf_annotations.py input.pdf output.pdf --fix-zoom
    uv run python fix_pdf_annotations.py input.pdf --no-banner

Flags:
    --inplace       Overwrite the original file (backs it up as filename.bkp.pdf)
    --fix-zoom      Also fix /XYZ zoom=1 destinations (restores original zoom behaviour)
    --no-banner     Suppress the ASCII banner (useful for CI / scripting)

Author : github.com/yourhandle
License: MIT
"""

# ─────────────────────────────────────────────────────────────────────────────
# Imports
# ─────────────────────────────────────────────────────────────────────────────
import argparse
import sys
import shutil
from pathlib import Path
from typing import Optional

try:
    import pikepdf
except ImportError:
    print("\n  [error] pikepdf is not installed.")
    print("          Run:  uv add pikepdf  (or  pip install pikepdf)\n")
    sys.exit(1)


# ─────────────────────────────────────────────────────────────────────────────
# Banner
# ─────────────────────────────────────────────────────────────────────────────

BANNER = r"""
  ╔══════════════════════════════════════════════════════════╗
  ║        PDF Annotation Fixer  ·  fix_pdf_annotations     ║
  ║   Fix Notein export artifacts: link borders + zoom snap  ║
  ╚══════════════════════════════════════════════════════════╝
"""

def print_banner():
    print(BANNER)


# ─────────────────────────────────────────────────────────────────────────────
# Core fix logic
# ─────────────────────────────────────────────────────────────────────────────

def fix_annotations(
    input_path: Path,
    output_path: Path,
    fix_zoom: bool = False,
) -> dict:
    """
    Open *input_path*, apply annotation fixes, write to *output_path*.

    Parameters
    ----------
    input_path  : source PDF (opened read-only via pikepdf)
    output_path : destination PDF (created or overwritten)
    fix_zoom    : if True, also neutralise forced /XYZ zoom=1 destinations

    Returns a stats dict with counters of every change made.
    """

    stats = {
        "pages_scanned":        0,
        "pages_with_links":     0,
        "borders_fixed":        0,   # /Border zeroed
        "bs_removed":           0,   # stale /BS dicts deleted
        "zoom_fixed":           0,   # /XYZ zoom → null
        "other_annots_skipped": 0,   # highlights, ink, etc. — untouched
        "errors":               0,
    }

    with pikepdf.open(input_path) as pdf:

        for page in pdf.pages:
            stats["pages_scanned"] += 1

            # Pages without any annotations are skipped immediately
            if "/Annots" not in page:
                continue

            page_had_link = False

            for annot_ref in page.Annots:

                # ── Resolve indirect reference ────────────────────────────
                # pikepdf yields either a Dictionary or an indirect-ref object
                # depending on how the PDF was structured internally.
                try:
                    annot = (
                        annot_ref
                        if isinstance(annot_ref, pikepdf.Dictionary)
                        else pdf.get_object(annot_ref.objgen)
                    )
                    if annot is None:
                        continue
                except Exception:
                    stats["errors"] += 1
                    continue

                # ── Skip non-Link annotations (highlights, ink, stamps…) ──
                # We must never touch the user's Notein annotations.
                if annot.get("/Subtype") != pikepdf.Name("/Link"):
                    stats["other_annots_skipped"] += 1
                    continue

                page_had_link = True

                # ── FIX 1 · Border ────────────────────────────────────────
                # /Border [horizontal_corner_radius, vertical_corner_radius, width]
                # A width of 0 makes the border invisible.
                # Setting all three to 0 is maximally compatible.
                annot["/Border"] = pikepdf.Array([
                    pikepdf.Integer(0),
                    pikepdf.Integer(0),
                    pikepdf.Integer(0),
                ])
                stats["borders_fixed"] += 1

                # /BS (Border Style dictionary) takes precedence over /Border
                # when both keys exist. Delete it so our /Border zeroing works.
                if "/BS" in annot:
                    del annot["/BS"]
                    stats["bs_removed"] += 1

                # ── FIX 2 · Zoom (optional) ───────────────────────────────
                if fix_zoom:
                    _fix_xyz_zoom(annot, stats)

            if page_had_link:
                stats["pages_with_links"] += 1

        # ── Save ─────────────────────────────────────────────────────────
        # We do NOT pass recompress_streams=True to avoid rewriting page
        # content streams — only annotation metadata is changed.
        pdf.save(output_path)

    return stats


def _fix_xyz_zoom(annot: pikepdf.Dictionary, stats: dict) -> None:
    """
    Find the GoTo destination on this annotation and, if it is an /XYZ array
    with a numeric zoom value, replace that zoom with PDF null (inherit zoom).

    Why build a new array instead of mutating dest_obj[4] in-place?
    pikepdf does not always propagate in-place index assignments on nested
    pikepdf.Array objects back into the parent object graph. Constructing a
    fresh pikepdf.Array and assigning it to the parent key guarantees the
    change is tracked and written to the output file.

    PDF spec reference (§ 12.3.2.2 — Explicit destinations):
        [page_ref, /XYZ, left, top, zoom]
        left / top : scroll position  (null → keep current)
        zoom       : magnification    (null → keep current viewer zoom)

    Notein hardcodes zoom=1 (100%) on every new annotation it adds, which
    forces the viewer to snap to 100% magnification when a link is clicked.
    """

    # Destinations can live in two places on a /Link annotation:
    #   /Dest        — direct array or named-destination string
    #   /A {/S /GoTo, /D <dest>}  — action-based GoTo

    dest_obj       = None
    dest_container = None   # object that owns the destination value
    dest_key       = None   # key within that object

    action      = annot.get("/A")
    direct_dest = annot.get("/Dest")

    if action is not None:
        # Action-based: look for {/S: /GoTo, /D: <dest>}
        if action.get("/S") == pikepdf.Name("/GoTo"):
            dest_obj       = action.get("/D")
            dest_container = action
            dest_key       = "/D"
    elif direct_dest is not None:
        dest_obj       = direct_dest
        dest_container = annot
        dest_key       = "/Dest"

    # Named destination strings ("ch01", "idm65" …) are resolved at render
    # time via the /Names/Dests table — their zoom is null already, skip them.
    if dest_obj is None or isinstance(dest_obj, (pikepdf.String, pikepdf.Name)):
        return

    if not isinstance(dest_obj, pikepdf.Array):
        return

    # Only /XYZ destinations carry an explicit zoom component.
    # Format: [page_ref, /XYZ, left, top, zoom]  — exactly 5 elements.
    if len(dest_obj) != 5:
        return
    if dest_obj[1] != pikepdf.Name("/XYZ"):
        return

    zoom_val = dest_obj[4]

    # Only patch if zoom is a concrete number, not already PDF null.
    # Modern pikepdf often returns Python primitives (int/float) here.
    if not isinstance(zoom_val, (pikepdf.Integer, pikepdf.Real, int, float)):
        return

    # Build a brand-new array with zoom replaced by Null().
    # page_ref (dest_obj[0]), left (dest_obj[2]), top (dest_obj[3]) are
    # intentionally preserved — only zoom changes.
    new_dest = pikepdf.Array([
        dest_obj[0],          # page indirect reference — untouched
        pikepdf.Name("/XYZ"),
        dest_obj[2],          # left  coordinate — untouched
        dest_obj[3],          # top   coordinate — untouched
        None,                 # zoom  was 1 (100%) → now null (inherit viewer zoom)
    ])
    dest_container[dest_key] = new_dest
    stats["zoom_fixed"] += 1


# ─────────────────────────────────────────────────────────────────────────────
# Backup helper
# ─────────────────────────────────────────────────────────────────────────────

def backup_original(path: Path) -> Path:
    """
    Rename *path* → *path*.bkp.pdf and return the backup Path.
    Any pre-existing .bkp.pdf is silently overwritten.

    Example:  FastAPI3.pdf  →  FastAPI3.bkp.pdf
    """
    backup = path.with_suffix(".bkp.pdf")
    shutil.move(str(path), str(backup))
    return backup


# ─────────────────────────────────────────────────────────────────────────────
# Pretty result printer
# ─────────────────────────────────────────────────────────────────────────────

def print_summary(
    stats: dict,
    input_path: Path,
    output_path: Path,
    backup: Optional[Path],
    fix_zoom: bool,
):
    """Render a compact, aligned result table to stdout."""

    W = 54  # inner table width

    def row(label, value, highlight=False):
        marker = "  ●" if highlight else "   "
        print(f"  │{marker} {label:<30} {str(value):>12}  │")

    print(f"\n  ┌{'─'*W}┐")
    print(f"  │{'  Results':^{W}}│")
    print(f"  ├{'─'*W}┤")
    row("Pages scanned",           stats["pages_scanned"])
    row("Pages with links",        stats["pages_with_links"])
    print(f"  ├{'─'*W}┤")
    row("Borders fixed",           stats["borders_fixed"],         highlight=True)
    row("/BS dicts removed",       stats["bs_removed"],            highlight=stats["bs_removed"] > 0)
    if fix_zoom:
        row("Zoom values nulled",  stats["zoom_fixed"],            highlight=True)
    row("Other annots skipped",    stats["other_annots_skipped"])
    if stats["errors"]:
        row("Errors",              stats["errors"],                highlight=True)
    print(f"  ├{'─'*W}┤")
    print(f"  │   {'Input':<14} {str(input_path.name)[:33]:>33}  │")
    print(f"  │   {'Output':<14} {str(output_path.name)[:33]:>33}  │")
    if backup:
        print(f"  │   {'Backup':<14} {str(backup.name)[:33]:>33}  │")
    print(f"  └{'─'*W}┘\n")


# ─────────────────────────────────────────────────────────────────────────────
# Interactive mode
# ─────────────────────────────────────────────────────────────────────────────

def interactive_mode():
    """
    Guided prompts for users who run the script with no CLI arguments.
    Accepts drag-and-drop paths (strips surrounding quotes automatically).
    """
    print("  Enter the path to your PDF (drag-and-drop works):")
    raw = input("  > ").strip().strip("'\"")
    input_path = Path(raw)

    if not input_path.exists():
        print(f"\n  [error] File not found: {input_path}\n")
        sys.exit(1)

    print("\n  Fix 1 (visible black link borders) is always applied.\n")

    # ── Zoom fix prompt ───────────────────────────────────────────────────
    print("  Fix 2 — Zoom snap fix")
    print("  Notein exports links with zoom=1, causing internal links to zoom")
    print("  into a specific word. This fix restores inherit-zoom behaviour,")
    print("  matching how the original unmodified PDF navigated.")
    fz_ans = input("  Apply zoom fix? [Y/n]: ").strip().lower()
    fix_zoom = fz_ans != "n"

    # ── Output mode prompt ────────────────────────────────────────────────
    print()
    print("  Output options:")
    print("  [1] Save as a new file  (default)")
    print("  [2] Replace original    (original renamed to .bkp.pdf)")
    mode = input("  Choose [1/2]: ").strip()
    inplace = mode == "2"

    if inplace:
        output_path = input_path
        backup = backup_original(input_path)
        actual_input = backup
        print(f"\n  Original backed up → {backup.name}")
    else:
        default_out = input_path.with_stem(input_path.stem + ".clean")
        print(f"\n  Output path (press Enter for: {default_out.name}):")
        raw_out = input("  > ").strip().strip("'\"")
        output_path = Path(raw_out) if raw_out else default_out
        actual_input = input_path
        backup = None

    return actual_input, output_path, fix_zoom, backup


# ─────────────────────────────────────────────────────────────────────────────
# CLI argument parser
# ─────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fix_pdf_annotations",
        description=(
            "Fix Notein export artifacts in PDFs:\n"
            "  1. Removes visible black borders from internal hyperlinks.\n"
            "  2. (Optional) Restores original zoom behaviour for internal links."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run python fix_pdf_annotations.py book.pdf\n"
            "  uv run python fix_pdf_annotations.py book.pdf clean.pdf\n"
            "  uv run python fix_pdf_annotations.py book.pdf --inplace\n"
            "  uv run python fix_pdf_annotations.py book.pdf --inplace --fix-zoom\n"
            "  uv run python fix_pdf_annotations.py book.pdf out.pdf --fix-zoom\n"
        ),
    )
    p.add_argument("input",       nargs="?", help="Input PDF path")
    p.add_argument("output",      nargs="?", help="Output PDF path (default: <input>.clean.pdf)")
    p.add_argument("--inplace",   action="store_true",
                   help="Overwrite the input file (original saved as .bkp.pdf)")
    p.add_argument("--fix-zoom",  action="store_true",
                   help="Also fix /XYZ zoom=1 destinations (restores page-jump behaviour)")
    p.add_argument("--no-banner", action="store_true",
                   help="Suppress the ASCII banner (useful for CI / scripting)")
    return p


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = build_parser()
    args   = parser.parse_args()

    if not args.no_banner:
        print_banner()

    # ── Resolve paths and mode ────────────────────────────────────────────
    if args.input is None:
        # No CLI args → launch interactive mode
        actual_input, output_path, fix_zoom, backup = interactive_mode()
    else:
        input_path = Path(args.input)
        if not input_path.exists():
            print(f"\n  [error] File not found: {input_path}\n")
            sys.exit(1)

        fix_zoom = args.fix_zoom

        if args.inplace:
            backup       = backup_original(input_path)
            actual_input = backup
            output_path  = input_path
            print(f"  Backup → {backup}")
        else:
            backup       = None
            actual_input = input_path
            output_path  = Path(args.output) if args.output else \
                           input_path.with_stem(input_path.stem + ".clean")

    # ── Run fixes ─────────────────────────────────────────────────────────
    fixes = ["border fix"]
    if fix_zoom:
        fixes.append("zoom fix")
    print(f"  Processing : {actual_input.name}")
    print(f"  Applying   : {', '.join(fixes)}\n")

    stats = fix_annotations(actual_input, output_path, fix_zoom=fix_zoom)

    # ── Print results ─────────────────────────────────────────────────────
    print_summary(stats, actual_input, output_path, backup, fix_zoom)

    if stats["errors"]:
        print(f"  ⚠  {stats['errors']} annotation(s) could not be parsed — skipped safely.\n")

    print(f"  ✓  Done  →  {output_path}\n")


if __name__ == "__main__":
    main()
