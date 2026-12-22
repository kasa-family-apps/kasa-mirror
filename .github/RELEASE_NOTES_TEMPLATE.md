<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Copy this into the GitHub release description. Remove the comments. A release is published only when the owner says so. -->
# KASA Mirror X.Y.Z

## Download

Microsoft Store (recommended; signed by the Store, automatic updates): https://apps.microsoft.com/detail/9NQK6K1V4JB3

Standalone installer, with the same version and features as the Store edition. **This Setup is not digitally signed.** Windows cannot confirm who published it, so SmartScreen or another protection may warn you. Take the warning seriously: download the file only from this official page, compare its SHA-256, and do not run it if the values differ.

<!-- The Setup is published unsigned and always called unsigned. Fill in the size and the SHA-256 from the final file only; never guess them. -->
| File | Size | SHA-256 |
|---|---|---|
| `KASA-Mirror-Setup.exe` | NN.N MB | `…` |

Designed for per-user installation without administrator elevation.

Check the file: `Get-FileHash .\KASA-Mirror-Setup.exe -Algorithm SHA256`

## What is new

- …

## Fixed

- …

## Known limits

- …

## Requirements

64-bit Windows (x86-64); Windows 11 is the confirmed desktop platform. Android devices: Android 10 (API 29) or newer over USB, with USB debugging enabled; Android 11 or newer for encrypted wireless debugging on the same local network. See FEATURES.md for compatibility notes.

## Source and licence

Source code of this version: the tag `vX.Y.Z` of this repository. Licence: GPL-3.0-or-later. Third-party components: `THIRD_PARTY_NOTICES.md`.
