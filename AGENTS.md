# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

---

## 5. PDF Restoration & Safety Guidelines (Project Decisions)

When modifying or enhancing PDF processing scripts in this codebase, strict preservation of **user annotations** and **document integrity** must take precedence over comprehensive feature restoration.

### 🛡️ Core Safety Stance
If a PDF catalog key sync or metadata transplantation carries any risk of overwriting or corrupting Notein annotations, page content streams, or user drawing vectors, **do not touch it.** Maintain absolute separation between annotation layers and navigation layers.

### ❌ Absolute Don'ts (Strict Constraints)
*   **DO NOT copy `/StructTreeRoot` (Accessibility Tag Tree)**: The Tagged PDF structure tree points to exact stream offsets and content MCIDs inside original page streams. Since Notein completely rewrites and regenerates page streams upon export, copying `/StructTreeRoot` will point to broken/non-existent objects, leading to corrupted accessibility tags and direct PDF reader crashes. We intentionally omit it to guarantee 100% file stability.
*   **DO NOT recompress content streams**: When saving repaired files in `fix_pdf_annotations.py`, never pass `recompress_streams=True` to `pdf.save()`. This prevents any modification or corruption of Notein's handwritten `/Ink` stylus drawing stream coordinates.
*   **DO NOT modify non-Link annotations**: During border/zoom correction loops, ignore all annotations where `/Subtype != /Link` (e.g. `/Ink`, `/Highlight`, `/Popup`, etc.).
*   **DO NOT mutate arrays in-place**: In `pikepdf`, in-place index mutation of coordinate arrays (e.g., `dest_obj[4] = None`) often fails to propagate inside pybind11 wrappers. Always allocate a brand-new `pikepdf.Array` object and re-assign it to the target key.

###  Do's (Best Practices)
*   **DO unwrap `ObjectHelper` instances**: Always wrap type checks in a `try...except TypeError` block to unwrap `.obj` from Page, Dictionary, or other proxy `ObjectHelper` wrappers before querying properties like `.objgen` or using them in `annot.make_indirect()`.
*   **DO enforce exact page count alignment**: Always verify `len(orig.pages) == len(annot.pages)` before syncing navigation metadata. Transplanting named references across mismatching page allocations corrupts the file.
*   **DO perform a zero-overwrite backup**: Always use `--inplace` with `backup_original()` so that `.bkp.pdf` files are safely created before files are overwritten.