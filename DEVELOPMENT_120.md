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

## Pending at first milestone (historical) / Da completare dopo il primo traguardo
- Windows GUI QA in both languages and on high-DPI monitors, complete OCR regression with the official bundled models, large-file >1GB stress/batch performance measurement.
- Drag and drop, fuller accessibility/keyboard audit and undo for general filter changes; expanded offline manual and diagnostics; release packaging and dependency/license audit. The current installer builder is intentionally not invoked for this development milestone; update its versioned outputs and installer metadata before building a 1.2.0 release.

## Second milestone / Secondo traguardo — 2026-12-25
- Windows-native PDF drop (up to 256 file paths per drop); only existing PDFs are queued, no automatic processing. Picker remains available if native registration fails. No privilege elevation or external drag-and-drop package.
- Optional 100–200% interface scaling on restart; effective scale is bounded by available desktop space. Keyboard pane navigation (F6 / Shift+F6), Ctrl+Shift+O and Ctrl+PageUp/PageDown. New labels and guidance in Italian and English.
- Added portable helper checks and Windows-only real WM_DROPFILES protocol exercise with synthetic unicode paths, including oversized-drop rejection. Source test suite: 11 passed locally, 3 Windows-specific tests passed in Windows CI. All 14 tests passed without skips: https://github.com/petrus1982/PDFPulito/actions/runs/51771736599.
- Local Linux stress test: 350 synthetic scanned-image pages, 1,101,330,765 bytes input (1.026 GiB). Interrupted after 50 pages, resumed from the checkpoint, 349-page output (25,304,016 bytes), one requested deletion and one manual rotation. Source SHA-256 unchanged. Test settings: 72 DPI, JPEG quality 80, OCR disabled, batch 10; elapsed processing including interruption and resume 56.27 seconds; peak process RSS 102,244 KiB (approximately 100 MiB, includes fixture generation). Not a prediction for normal production material or high-resolution OCR.
- Reproducible optional benchmark: from repository root run `python benchmarks/stress_pdf.py` (requires several GB free temporary disk space; creates and removes synthetic input only). Not included in routine CI.
- Remaining: real Windows Explorer drag with system DPI and multiple monitors; multilingual full-layout QA; OCR and production-quality 300 DPI stress tests; packaging, license review, installer and portable validation. Stable 1.1.0 remains untouched.
