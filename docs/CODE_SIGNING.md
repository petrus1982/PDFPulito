# Code signing policy — PDFPulito

**Status (24 December 2026): free open-source code signing application submitted to SignPath Foundation on 24 December 2026; the web form confirmed receipt. No provider has approved PDFPulito and no release is signed yet.** The current RC1 remains unchanged. SignPath Foundation and SignPath.io are prospective providers, not certification or endorsement of this project.

## Roles and responsibilities

- Maintainer / committer: [Pietro Morena](https://github.com/petrus1982), repository owner.
- Reviewer: Pietro Morena reviews proposed external changes before merge, including build scripts and workflow changes.
- Release/signing approver: Pietro Morena must manually approve every request after testing, checking the source commit, dependencies, and unsigned artifact hashes. No automated approval.
- All contributors with trusted roles must enable MFA on GitHub and on the signing provider before signing. MFA status has not been independently verified. Do not share keys, approval codes or credentials.

## Scope and build integrity

- Only project-owned Windows launcher `PDFPulito.exe` and installer are candidates for signing. The portable ZIP is an archive, not an Authenticode executable; it must contain the appropriately signed launcher. Third-party Python, Java, DLLs and libraries retain their upstream signatures/licenses and must not be re-signed using the project's subscription. The uninstaller needs a separate supported signing procedure approved by the provider.
- The [Windows build workflow](../.github/workflows/windows-build.yml) uses a standard GitHub-hosted Windows x64 runner with read-only permissions. Project code and NSIS scripts are checked out from the exact commit. The font, OCR models and veraPDF JAR are extracted by explicit filename and checked against pinned SHA-256 values; the published source ZIP is not used as a source of executable application code. Python, Java, wheels and NSIS have fixed versions and digests.
- The build runs tests and local diagnostics, compiles new project-owned executables, checks package contents and tests installer/uninstaller on the disposable runner. A successful run must be observed before relying on its results. The [second Windows CI run](https://github.com/petrus1982/PDFPulito/actions/runs/51610923563) passed all 251 tests and the six full diagnostic checks and compiled both unsigned packages; it stopped at the 7-Zip NSIS parser. The build was updated to check the actual installed payload file-by-file, rather than relying on that parser.
- No signing credential, signing action, certificate, artifact upload, cache, or automatic release publication is enabled during preparation. After approval, signing must use artifacts produced by a trusted build, with a manual signing approval; only enable artifact storage after confirming the applicable free allowance. Sign the launcher before creating the final installer and portable, sign the final installer, verify signatures and timestamp, regenerate SHA-256 for the resulting artifacts and publish a new release. Preserve the previous RC1/tag and checksum file.

## Privacy policy

PDFPulito processes PDFs, images and OCR locally on the user's computer. Its design does not transmit documents or diagnostic data to online services or include telemetry; the diagnostic report is saved locally only at the user's request. Links in documentation may open websites when chosen by the user. Source code hosting and downloads use GitHub; its privacy policy applies when visiting the site. Third-party runtime components and their licenses are described in [THIRD_PARTY.md](../THIRD_PARTY.md). Report issues without attaching personal documents or credentials.

## Current limitations

The project is newly released; a verified community/user base has not been established. Signing eligibility is at the provider's discretion. Authenticode signatures do not guarantee elimination of Microsoft Defender SmartScreen warnings. See [SignPath Foundation conditions](https://signpath.org/terms) and [trusted GitHub build requirements](https://docs.signpath.io/trusted-build-systems/github).
