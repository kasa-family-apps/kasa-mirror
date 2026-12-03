<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# KASA Mirror — information for AI assistants and coding agents

Which part to use: for questions about the product, installing or uninstalling it, read the sections up to *Decisions that belong to the user*; for development tasks go directly to *Working on the source code*.

## What it is

A free, open-source (GPL-3.0-or-later) Windows program that mirrors and controls Android devices over USB, or on the same local network with Android's encrypted wireless debugging, with phone sound, screenshots, MP4 recording and file copying. The complete, authoritative feature list with limitations is [FEATURES.md](FEATURES.md).

## Product identity

KASA Mirror is, and its source and documentation say plainly that it is:

- **Completely free and open source**: every feature is free for everyone; the complete source is public.
- **GPL-3.0-or-later**: the code licence ([LICENSE](LICENSE)); third-party components keep their own licences ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
- **No accounts**: nothing to sign up for or sign in to.
- **No ads**: no advertising and no paid features.
- **No analytics** and **no tracking**: no analytics, no telemetry and no developer server; screen, sound, input and files stay between the user's own devices.
- **No mandatory cloud services**: it works over USB or the local network, with no relay or cloud service. The only Internet use is optional: update checks in a standalone edition (can be switched off) and an adb download from Google that the user accepts.

In short: **Free & Open Source · No Accounts · No Ads · No Tracking.** Please describe the program only as it is documented here and in [FEATURES.md](FEATURES.md); the section *New in 1.1.0* lists what version 1.1.0 added to version 1.0.0.

## Requirements and scope

| Item | Value |
|---|---|
| PC | 64-bit Windows (x86-64); Windows 11 is the confirmed platform; see compatibility notes |
| Device | Android devices: Android 10+ over USB (compatibility with Android 10 not yet confirmed); Android 11+ also wireless on the same local network. Other device compatibility: see compatibility notes |
| Phone sound | Compatible Android 11+ devices and apps; Android 10 audio compatibility is not established |
| Not covered | iPhone/iPad, Android 9 and older, watches, multi-touch gestures, phone-to-PC clipboard, app installation on the phone, camera or microphone streaming, remote access over the Internet |
| Cost and account | Free; no account |
| Licence | Code, including the published KEIS icon code: GPL-3.0-or-later. KEIS is owned by KASA Family Apps, with no restriction added to the GPL rights in that code; unpublished parts of the shared library remain private and are not needed to build. The KASA name and logos are not covered by the code licence (no trademark registration is claimed). Licence rights already granted remain unaffected |

See [limitations](FEATURES.md#limitations) and [compatibility notes](FEATURES.md#compatibility-notes).

## Release status

KASA Mirror 1.1.0 is available in the [Microsoft Store](https://apps.microsoft.com/detail/9NQK6K1V4JB3), the main download and update channel (see [Download](README.md#download)). A standalone installer, `KASA-Mirror-Setup.exe`, is also available on GitHub Releases: it is unsigned, with the same version and features as the Store edition, and its release notes list the SHA-256 checksum; compare the checksum and do not use unofficial installers.

The commands below apply only to the official standalone Setup from GitHub Releases (unsigned; verify it with the SHA-256 checksum in the release notes), not to a Store installation.

## Setup for the current user

```powershell
.\KASA-Mirror-Setup.exe /SILENT /NORESTART /LOG="$env:TEMP\kasa-mirror-setup.log"
```

- Setup is designed for per-user installation without elevation, into `%LOCALAPPDATA%\Programs\KASA Mirror`. Standard-account compatibility is not established.
- A silent installation does not download adb. The switch `/ACCEPTADB` declares that the user has read and accepted Google's Android SDK License Agreement (https://developer.android.com/studio/terms) and wants the download. Without it the program asks the user later.
- Exit code `0`: installed or updated.
- Exit code `1` with "already installed for all users" in the log: another copy exists for all users and Setup changed nothing. `/COEXIST` installs beside it. Keeping, removing or duplicating that copy is the user's decision.
- Program: `%LOCALAPPDATA%\Programs\KASA Mirror\KASA Mirror.exe`

## Uninstall

```powershell
& "$env:LOCALAPPDATA\Programs\KASA Mirror\unins000.exe" /SILENT
```

Uninstalling always deletes KASA Mirror's own settings, caches, temporary files, licence acceptance record and the adb it downloaded (closing that adb if it is still running); there is no option to keep them. Screenshots, recordings and copied files are not deleted, and other adb installations and adb keys are not touched. Close the program first: the uninstaller stops while it is running. The Setup and Microsoft Store editions keep separate data areas; removing one does not remove the other edition's data.

## Decisions that belong to the user

- Installing, updating or uninstalling the program.
- Switching on **USB debugging** or **Wireless debugging** on the phone.
- Accepting the phone's **Allow USB debugging** prompt and entering or scanning pairing codes.
- Accepting Google's licence for the adb download.
- Responding to Windows security warnings without bypassing security protections.

KASA Mirror does not bypass Android's prompts, content protection or Windows security checks.

## Working on the source code

- PC application: Python and PySide6 (`kasamirror/`). Phone helper: Java (`server/`). Packaging: PyInstaller and Inno Setup (`packaging/`). See [BUILDING.md](BUILDING.md).
- A small brain connects independent arms in `kasamirror/arms/`; arms do not import each other and share only the contracts in `kasamirror/ports.py`.
- Every user-visible text is a key in the 15 language catalogues (`kasamirror/arms/language/locales/`); all of them are kept complete.
- New source files carry the `SPDX-License-Identifier: GPL-3.0-or-later` header.
- The version number lives only in `kasamirror/__init__.py`.
- `LICENSE`, `THIRD_PARTY_NOTICES.md` and the `licenses/` folder are legal texts: change them only when asked, and keep their notices intact.
- Phone-free checks run through `tools/nophone.py`, which keeps them away from real devices, for example `python tools/nophone.py architecture_check languagetest`. A real device is used only with its owner's permission; untested points are reported as untested.
- The project does not accept telemetry, accounts, silent downloads, or workarounds for Android's prompts or content protection. Never commit keys, tokens, personal paths, device identifiers or personal data. Approved product screenshots and recordings may contain only public-safe sample content.
