# PDFPulito 1.2.0-dev — Studio / development preview

Development branch only. The published 1.1.0 release, installers, checksums and Microsoft submissions are not changed. Do not distribute as a stable release.

## First milestone / Primo traguardo
- Light, dark and Windows system appearance; document queue and bounded thumbnail navigation; large alternating or side-by-side preview.
- Undo/redo for planned page cleaning/deletion/rotation only (not files already written).
- Explicit JSON session save/load with settings, page plans and source size/mtime validation; original PDFs are never overwritten. Session files contain local document paths; keep them private.
- Read-only scan-quality assessment; heuristic suggested filters require confirmation. Real output should be reviewed.
- Size estimate based on compressed output from up to five retained sample pages; not a guarantee.
- Local bounded processing history. Existing Document Studio offers OCR/text search and explicit page plans.
- Optional manual stable-release lookup against GitHub; no downloads, installation or background network access.
- Existing processing checkpoints retained; MuPDF cache released after each batch.

## Tests / Collaudi
`python -m unittest -v test_studio_dev` — synthetic PDF only. The Windows GUI test is mandatory on Windows; it is skipped on non-Windows platforms. No live update query during tests. No real OCR verification without the pinned traineddata. No changes to Microsoft submissions.

## Still pending / Da completare
- Windows GUI QA in both languages and on high-DPI monitors, complete OCR regression with the official bundled models, large-file >1GB stress/batch performance measurement.
- Drag and drop, fuller accessibility/keyboard audit and undo for general filter changes; expanded offline manual and diagnostics; release packaging and dependency/license audit. The current installer builder is intentionally not invoked for this development milestone; update its versioned outputs and installer metadata before building a 1.2.0 release.
