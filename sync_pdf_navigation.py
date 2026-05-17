#!/usr/bin/env python3
"""
sync_pdf_navigation.py
======================
Copies the navigation structure (table of contents / outlines + the /Names/Dests
named-destination lookup table) from an *original* clean PDF into an *annotated*
PDF that was exported by Notein (or processed by fix_pdf_annotations.py).

Why is this needed?
───────────────────
When Notein exports an annotated PDF it:

  1. Drops the /Names/Dests lookup table that maps short identifiers like
     "ch01" or "idm65" to exact page positions.  Without this table, named
     destination links in strict viewers (Google Drive PDF viewer, some
     mobile readers) cannot resolve and silently fail.

  2. Replaces the clean /XYZ null-zoom destinations in the outline (TOC
     sidebar) with /XYZ zoom=1 entries, so clicking a chapter in the TOC
     panel also snaps to 100% zoom.

This script transplants three things from the original PDF into the annotated
copy — without touching any of the Notein ink, highlights, or text annotations:

  • /Names/Dests  — the full named-destination lookup tree
  • /Outlines     — the bookmark / TOC tree with all chapter entries
  • /PageLabels   — page number labelling scheme (roman numerals for front
                    matter, arabic for body) so page numbers display correctly

The page count of both PDFs must match exactly.  If they differ, the script
aborts with an informative error — transplanting navigation from a differently-
paginated document would corrupt all destination page references.

Supports two usage modes:
  • Interactive  — run with no arguments; guided prompts + drag-and-drop input
  • CLI          — pass arguments directly for scripting / batch use

Usage (interactive):
    uv run python sync_pdf_navigation.py

Usage (CLI):
    uv run python sync_pdf_navigation.py original.pdf annotated.pdf
    uv run python sync_pdf_navigation.py original.pdf annotated.pdf output.pdf
    uv run python sync_pdf_navigation.py original.pdf annotated.pdf --inplace
    uv run python sync_pdf_navigation.py original.pdf annotated.pdf --inplace --skip-outlines
    uv run python sync_pdf_navigation.py original.pdf annotated.pdf --no-banner

Flags:
    --inplace          Overwrite the annotated file (backs it up as .bkp.pdf)
    --skip-outlines    Copy /Names/Dests only; leave the TOC tree untouched
    --skip-names       Copy /Outlines only; leave the /Names/Dests table untouched
    --no-banner        Suppress the ASCII banner

Author : Nitish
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
  ║       PDF Navigation Sync  ·  sync_pdf_navigation       ║
  ║  Restore TOC + named destinations from original book     ║
  ╚══════════════════════════════════════════════════════════╝
"""

def print_banner():
    print(BANNER)


# ─────────────────────────────────────────────────────────────────────────────
# Core sync logic
# ─────────────────────────────────────────────────────────────────────────────

def sync_navigation(
    original_path: Path,
    annotated_path: Path,
    output_path: Path,
    sync_outlines: bool = True,
    sync_names: bool = True,
) -> dict:
    """
    Transplant navigation structures from *original_path* into a copy of
    *annotated_path* written to *output_path*.

    Parameters
    ----------
    original_path  : the clean, unmodified source PDF (the book as published)
    annotated_path : the Notein-exported / pikepdf-processed PDF to fix
    output_path    : where to write the result
    sync_outlines  : copy /Outlines (TOC bookmark tree)
    sync_names     : copy /Names/Dests (named destination lookup table)

    Returns a stats dict.

    How page references are transplanted
    ─────────────────────────────────────
    Named destinations and outline entries contain indirect references to page
    objects (e.g. "page 7 of the original").  The annotated PDF has *different*
    page object IDs even though the page content is identical — Notein
    re-creates the page objects when it exports.

    Strategy:
      • Build a mapping: original_page_index → annotated_page_object
        (both PDFs must have the same page count for this to be valid)
      • Deep-copy every navigation object from the original into the annotated
        PDF's object space, rewriting any page indirect references using the
        mapping above.
      • Point /Root /Outlines and /Root /Names to the new copies.

    All other keys in /Root (metadata, viewer preferences, etc.) are left
    untouched so the annotated PDF's properties are preserved.
    """

    stats = {
        "page_count":           0,
        "named_dests_copied":   0,
        "outline_items_copied": 0,
        "page_labels_copied":   False,
        "lang_copied":          False,
        "page_layout_copied":   False,
        "viewer_prefs_copied":  False,
        "metadata_copied":      False,
        "errors":               0,
    }

    with pikepdf.open(original_path, suppress_warnings=True) as orig, \
         pikepdf.open(annotated_path, suppress_warnings=True) as annot:

        orig_pages  = list(orig.pages)
        annot_pages = list(annot.pages)

        # ── Page count guard ──────────────────────────────────────────────
        if len(orig_pages) != len(annot_pages):
            print(
                f"\n  [error] Page count mismatch:\n"
                f"          Original : {len(orig_pages)} pages\n"
                f"          Annotated: {len(annot_pages)} pages\n"
                f"\n  Navigation references are tied to specific page objects.\n"
                f"  Both PDFs must have the same number of pages.\n"
            )
            sys.exit(1)

        stats["page_count"] = len(annot_pages)

        # ── Build page-index → annotated page object mapping ─────────────
        # We use the 0-based index as the bridge between the two PDFs.
        # annot_page_for[i] gives the annotated PDF's page object that
        # corresponds to original page index i.
        annot_page_for = {i: annot_pages[i].objgen for i in range(len(annot_pages))}

        # Build the reverse map: original page objgen → its 0-based index
        orig_objgen_to_idx = {p.objgen: i for i, p in enumerate(orig_pages)}

        copied_objects = {}

        def transplant_smart(orig_obj):
            try:
                is_obj = isinstance(orig_obj, pikepdf.Object)
            except TypeError:
                # ObjectHelper throws TypeError on isinstance(..., pikepdf.Object)
                orig_obj = orig_obj.obj
                is_obj = True

            if is_obj and orig_obj.is_indirect:
                objgen = orig_obj.objgen
                if objgen in orig_objgen_to_idx:
                    idx = orig_objgen_to_idx[objgen]
                    return annot_pages[idx].obj

                if objgen in copied_objects:
                    return copied_objects[objgen]

                try:
                    resolved = orig.get_object(objgen)
                    if isinstance(resolved, pikepdf.Dictionary):
                        new_obj = pikepdf.Dictionary()
                        new_ref = annot.make_indirect(new_obj)
                        copied_objects[objgen] = new_ref
                        for key, val in resolved.items():
                            res = transplant_smart(val)
                            if res is not None:
                                try:
                                    new_obj[key] = res
                                except Exception:
                                    pass
                        return new_ref
                    elif isinstance(resolved, pikepdf.Array):
                        new_obj = pikepdf.Array()
                        new_ref = annot.make_indirect(new_obj)
                        copied_objects[objgen] = new_ref
                        for val in resolved:
                            res = transplant_smart(val)
                            if res is not None:
                                try:
                                    new_obj.append(res)
                                except Exception:
                                    pass
                        return new_ref
                    else:
                        new_ref = annot.make_indirect(transplant_smart(resolved))
                        copied_objects[objgen] = new_ref
                        return new_ref
                except Exception:
                    stats["errors"] += 1
                    return None

            if isinstance(orig_obj, pikepdf.Dictionary):
                new_dict = pikepdf.Dictionary()
                for key, val in orig_obj.items():
                    res = transplant_smart(val)
                    if res is not None:
                        try:
                            new_dict[key] = res
                        except Exception:
                            pass
                return new_dict

            if isinstance(orig_obj, pikepdf.Array):
                new_arr = pikepdf.Array()
                for val in orig_obj:
                    res = transplant_smart(val)
                    if res is not None:
                        try:
                            new_arr.append(res)
                        except Exception:
                            pass
                return new_arr

            if isinstance(orig_obj, pikepdf.Name): return pikepdf.Name(str(orig_obj))
            if isinstance(orig_obj, pikepdf.String): return pikepdf.String(str(orig_obj))
            if isinstance(orig_obj, pikepdf.Integer): return pikepdf.Integer(int(orig_obj))
            if isinstance(orig_obj, pikepdf.Real): return pikepdf.Real(float(orig_obj))
            if isinstance(orig_obj, pikepdf.Boolean): return pikepdf.Boolean(bool(orig_obj))

            return orig_obj

        orig_root  = orig.Root
        annot_root = annot.Root

        # ── Sync /Names/Dests ─────────────────────────────────────────────
        if sync_names:
            if "/Names" in orig_root:
                orig_names = orig_root["/Names"]
                if "/Dests" in orig_names:
                    # Transplant the entire /Dests name tree
                    new_dests = transplant_smart(orig_names["/Dests"])
                    if new_dests is None:
                        new_dests = pikepdf.Dictionary()

                    # Count how many named destinations we copied
                    def count_name_pairs(node):
                        n = 0
                        if "/Names" in node:
                            n += len(node["/Names"]) // 2
                        if "/Kids" in node:
                            for kid in node["/Kids"]:
                                n += count_name_pairs(kid)
                        return n

                    stats["named_dests_copied"] = count_name_pairs(new_dests)

                    # Attach into annotated PDF's /Names tree
                    if "/Names" not in annot_root:
                        annot_root["/Names"] = pikepdf.Dictionary()
                    annot_root["/Names"]["/Dests"] = annot.make_indirect(new_dests)

        # ── Sync /Outlines (TOC bookmark tree) ───────────────────────────
        if sync_outlines:
            if "/Outlines" in orig_root:
                new_outlines = transplant_smart(orig_root["/Outlines"])
                if new_outlines is None:
                    new_outlines = pikepdf.Dictionary()

                # Count total outline items by traversing the linked list
                def count_outline_items(node):
                    n = 0
                    cur = node.get("/First")
                    while cur is not None:
                        n += 1
                        n += count_outline_items(cur)
                        cur = cur.get("/Next")
                    return n

                stats["outline_items_copied"] = count_outline_items(new_outlines)
                annot_root["/Outlines"] = annot.make_indirect(new_outlines)

                # Set /PageMode so the TOC panel opens by default (optional UX touch)
                annot_root["/PageMode"] = pikepdf.Name("/UseOutlines")

        # ── Sync /PageLabels ─────────────────────────────────────────────
        # PageLabels define how page numbers are displayed (e.g. Roman
        # numerals for front matter).  Safe to always copy if present.
        if "/PageLabels" in orig_root:
            try:
                new_labels = transplant_smart(orig_root["/PageLabels"])
                annot_root["/PageLabels"] = annot.make_indirect(new_labels)
                stats["page_labels_copied"] = True
            except Exception:
                stats["errors"] += 1

        # ── Sync Safe Document-Level Catalog Keys ────────────────────────
        if "/Lang" in orig_root:
            try:
                new_lang = transplant_smart(orig_root["/Lang"])
                annot_root["/Lang"] = annot.make_indirect(new_lang)
                stats["lang_copied"] = True
            except Exception:
                stats["errors"] += 1

        if "/PageLayout" in orig_root:
            try:
                new_layout = transplant_smart(orig_root["/PageLayout"])
                annot_root["/PageLayout"] = annot.make_indirect(new_layout)
                stats["page_layout_copied"] = True
            except Exception:
                stats["errors"] += 1

        if "/ViewerPreferences" in orig_root:
            try:
                new_prefs = transplant_smart(orig_root["/ViewerPreferences"])
                annot_root["/ViewerPreferences"] = annot.make_indirect(new_prefs)
                stats["viewer_prefs_copied"] = True
            except Exception:
                stats["errors"] += 1

        try:
            with orig.open_metadata() as orig_meta:
                with annot.open_metadata() as annot_meta:
                    for k, v in orig_meta.items():
                        annot_meta[k] = v
            stats["metadata_copied"] = True
        except Exception:
            pass

        # ── Write output ─────────────────────────────────────────────────
        annot.save(output_path)

    return stats


# ─────────────────────────────────────────────────────────────────────────────
# Backup helper
# ─────────────────────────────────────────────────────────────────────────────

def backup_original(path: Path) -> Path:
    """Rename *path* to *path*.bkp.pdf and return the backup path."""
    backup = path.with_suffix(".bkp.pdf")
    shutil.move(str(path), str(backup))
    return backup


# ─────────────────────────────────────────────────────────────────────────────
# Pretty result printer
# ─────────────────────────────────────────────────────────────────────────────

def print_summary(
    stats: dict,
    original_path: Path,
    annotated_path: Path,
    output_path: Path,
    backup: Optional[Path],
):
    W = 54

    def row(label, value, highlight=False):
        marker = "  ●" if highlight else "   "
        print(f"  │{marker} {label:<30} {str(value):>12}  │")

    print(f"\n  ┌{'─'*W}┐")
    print(f"  │{'  Results':^{W}}│")
    print(f"  ├{'─'*W}┤")
    row("Pages synced",             stats["page_count"])
    row("Named dests copied",       stats["named_dests_copied"],   highlight=True)
    row("TOC items copied",         stats["outline_items_copied"], highlight=True)
    row("Page labels copied",       "yes" if stats["page_labels_copied"] else "no")
    row("Document lang copied",     "yes" if stats["lang_copied"] else "no")
    row("Page layout copied",       "yes" if stats["page_layout_copied"] else "no")
    row("Viewer prefs copied",      "yes" if stats["viewer_prefs_copied"] else "no")
    row("Metadata copied",          "yes" if stats["metadata_copied"] else "no")
    if stats["errors"]:
        row("Errors / warnings",    stats["errors"],               highlight=True)
    print(f"  ├{'─'*W}┤")
    print(f"  │   {'Original':<14} {str(original_path.name)[:33]:>33}  │")
    print(f"  │   {'Annotated':<14} {str(annotated_path.name)[:33]:>33}  │")
    print(f"  │   {'Output':<14} {str(output_path.name)[:33]:>33}  │")
    if backup:
        print(f"  │   {'Backup':<14} {str(backup.name)[:33]:>33}  │")
    print(f"  └{'─'*W}┘\n")


# ─────────────────────────────────────────────────────────────────────────────
# Interactive mode
# ─────────────────────────────────────────────────────────────────────────────

def interactive_mode():
    """Guided prompts for no-argument invocation. Strips drag-and-drop quotes."""

    def get_path(prompt, must_exist=True):
        print(f"  {prompt}")
        raw = input("  > ").strip().strip("'\"")
        p = Path(raw)
        if must_exist and not p.exists():
            print(f"\n  [error] File not found: {p}\n")
            sys.exit(1)
        return p

    print("  This script copies the TOC and named destinations from an original")
    print("  clean PDF into a Notein-annotated (or pikepdf-processed) PDF.\n")

    original_path  = get_path("Path to the ORIGINAL clean PDF (the source book):")
    annotated_path = get_path("Path to the ANNOTATED PDF (Notein export / fixed copy):")

    print()
    print("  What to sync:")
    print("  [1] Both /Names/Dests and /Outlines (TOC)  ← recommended")
    print("  [2] /Names/Dests only")
    print("  [3] /Outlines (TOC) only")
    choice = input("  Choose [1/2/3]: ").strip()
    sync_names    = choice != "3"
    sync_outlines = choice != "2"

    print()
    print("  Output options:")
    print("  [1] Save as a new file  (default)")
    print("  [2] Replace annotated file  (original renamed to .bkp.pdf)")
    mode = input("  Choose [1/2]: ").strip()
    inplace = mode == "2"

    if inplace:
        output_path    = annotated_path
        backup         = backup_original(annotated_path)
        actual_annot   = backup
        print(f"\n  Annotated file backed up → {backup.name}")
    else:
        default_out  = annotated_path.with_stem(annotated_path.stem + ".synced")
        print(f"\n  Output path (press Enter for: {default_out.name}):")
        raw_out = input("  > ").strip().strip("'\"")
        output_path  = Path(raw_out) if raw_out else default_out
        actual_annot = annotated_path
        backup       = None

    return original_path, actual_annot, output_path, sync_names, sync_outlines, backup


# ─────────────────────────────────────────────────────────────────────────────
# CLI argument parser
# ─────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sync_pdf_navigation",
        description=(
            "Restore TOC and named destinations in a Notein-exported PDF\n"
            "by copying them from the original clean PDF.\n\n"
            "Both PDFs must have the same number of pages."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run python sync_pdf_navigation.py original.pdf annotated.pdf\n"
            "  uv run python sync_pdf_navigation.py original.pdf annotated.pdf synced.pdf\n"
            "  uv run python sync_pdf_navigation.py original.pdf annotated.pdf --inplace\n"
            "  uv run python sync_pdf_navigation.py original.pdf annotated.pdf --skip-outlines\n"
        ),
    )
    p.add_argument("original",        nargs="?", help="Original clean PDF (navigation source)")
    p.add_argument("annotated",       nargs="?", help="Notein-exported / annotated PDF to fix")
    p.add_argument("output",          nargs="?", help="Output path (default: <annotated>.synced.pdf)")
    p.add_argument("--inplace",       action="store_true",
                   help="Overwrite the annotated file (saved as .bkp.pdf first)")
    p.add_argument("--skip-outlines", action="store_true",
                   help="Do not copy /Outlines (TOC) — only sync /Names/Dests")
    p.add_argument("--skip-names",    action="store_true",
                   help="Do not copy /Names/Dests — only sync /Outlines (TOC)")
    p.add_argument("--no-banner",     action="store_true",
                   help="Suppress the ASCII banner")
    return p


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = build_parser()
    args   = parser.parse_args()

    if not args.no_banner:
        print_banner()

    if args.original is None:
        orig_path, actual_annot, output_path, sync_names, sync_outlines, backup = \
            interactive_mode()
    else:
        orig_path = Path(args.original)
        ann_path  = Path(args.annotated) if args.annotated else None

        if not orig_path.exists():
            print(f"\n  [error] Original not found: {orig_path}\n"); sys.exit(1)
        if ann_path is None:
            print(f"\n  [error] Annotated PDF path is required in CLI mode.\n"); sys.exit(1)
        if not ann_path.exists():
            print(f"\n  [error] Annotated not found: {ann_path}\n"); sys.exit(1)

        sync_names    = not args.skip_names
        sync_outlines = not args.skip_outlines

        if args.inplace:
            backup       = backup_original(ann_path)
            actual_annot = backup
            output_path  = ann_path
            print(f"  Backup → {backup}")
        else:
            backup       = None
            actual_annot = ann_path
            output_path  = Path(args.output) if args.output else \
                           ann_path.with_stem(ann_path.stem + ".synced")

    # ── Run ───────────────────────────────────────────────────────────────
    parts = []
    if sync_names:    parts.append("/Names/Dests")
    if sync_outlines: parts.append("/Outlines (TOC)")
    print(f"  Original   : {orig_path.name}")
    print(f"  Annotated  : {actual_annot.name}")
    print(f"  Syncing    : {', '.join(parts)}\n")

    stats = sync_navigation(
        orig_path, actual_annot, output_path,
        sync_outlines=sync_outlines,
        sync_names=sync_names,
    )

    print_summary(stats, orig_path, actual_annot, output_path, backup)

    if stats["errors"]:
        print(f"  ⚠  {stats['errors']} object(s) could not be transplanted — skipped safely.\n")

    print(f"  ✓  Done  →  {output_path}\n")


if __name__ == "__main__":
    main()
