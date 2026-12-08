<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# KASA Mirror — information for AI assistants and coding agents

Version 1.2.0 is available as the [standalone Setup on GitHub](https://github.com/kasa-family-apps/kasa-mirror/releases/tag/v1.2.0). Version 1.2.0 is also available in the [Microsoft Store](https://apps.microsoft.com/detail/9NQK6K1V4JB3).

Which part to use: for questions about the product, installing or uninstalling it, read the sections up to *Decisions that belong to the user*; for development tasks go directly to *Working on the source code*.

## What it is

A free, open-source (GPL-3.0-or-later) Windows program that mirrors and controls Android devices over USB, or on the same local network with Android's encrypted wireless debugging, with phone sound, screenshots, MP4 recording and file copying. The complete, authoritative feature list with limitations is [FEATURES.md](FEATURES.md).

## Product identity

KASA Mirror is, and its source and documentation say plainly that it is:

- **Completely free and open source**: every feature is free for everyone; the complete source is public.
- **GPL-3.0-or-later**: the code licence ([LICENSE](LICENSE)); third-party components keep their own licences ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
- **No accounts**: nothing to sign up for or sign in to.
- **No ads**: no advertising and no paid features.
- **No analytics** and **no tracking**: no analytics, no telemetry and no developer server; Mirror's own transfers are local; an external agent may process the information it receives under its own policy.
- **No mandatory cloud services**: it works over USB or the local network, with no relay or cloud service. The only Internet use is optional: update checks in a standalone edition (can be switched off) and an adb download from Google that the user accepts.

In short: **Free & Open Source · No Accounts · No Ads · No Tracking.** Please describe the program only as it is documented here and in [FEATURES.md](FEATURES.md); the section *New in 1.1.0* lists what version 1.1.0 added to version 1.0.0.

## Requirements and scope

| Item | Value |
|---|---|
| PC | 64-bit Windows (x86-64); Windows 11 is the confirmed platform; see compatibility notes |
| Device | Android devices: Android 10+ over USB (compatibility with Android 10 not yet confirmed); Android 11+ also wireless on the same local network. Other device compatibility: see compatibility notes |
| Phone sound | Compatible Android 11+ devices and apps; Android 10 audio compatibility is not established |
| Not covered | iPhone/iPad, Android 9 and older, watches, multi-touch gestures, app installation on the phone, camera or microphone streaming, remote access over the Internet |
| Cost and account | Free; no account |
| Licence | Code, including the published KEIS icon code: GPL-3.0-or-later. KEIS is owned by KASA Family Apps, with no restriction added to the GPL rights in that code; unpublished parts of the shared library remain private and are not needed to build. The KASA name and logos are not covered by the code licence (no trademark registration is claimed). Licence rights already granted remain unaffected |

See [limitations](FEATURES.md#limitations) and [compatibility notes](FEATURES.md#compatibility-notes).

## Release status

KASA Mirror is available in the [Microsoft Store](https://apps.microsoft.com/detail/9NQK6K1V4JB3), the main download and update channel (see [Download](README.md#download)). A standalone installer, `KASA-Mirror-Setup.exe`, is also available on GitHub Releases: it is unsigned, with the same version and features as the Store edition, and its release notes list the SHA-256 checksum; compare the checksum and do not use unofficial installers.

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

Uninstalling always deletes KASA Mirror's own settings, caches, temporary files, licence acceptance record and the adb it downloaded (closing that adb if it is still running); there is no option to keep them. Screenshots, recordings and copied files are not deleted, and other adb installations and adb keys are not touched. Close visible windows first. Since version 1.2.0, the standalone installer and uninstaller close their own windowless agent helpers automatically. The uninstaller attempts to remove the agent registrations it created; independently created registrations are not automatically removed. The Setup and Microsoft Store editions keep separate data areas; removing one does not remove the other edition's data.

## Using KASA Mirror's local agent tools (since 1.2.0)

- Open Manage connections on Devices or the AI agents settings. Scanning looks for supported agent programs already on the PC and does not change settings. Mirror does not link accounts, install agents, request API keys or provider logins, or connect to AI providers. Connect or Disconnect changes Mirror's own registration in the agent program; some clients need restarting. A connection mark means a registration exists, not that an agent is working.
- Codex, Claude Code and OpenCode have been used in real sessions. Copilot CLI, Gemini CLI, Cursor and VS Code configurations are offered but their actual end-to-end use is not yet verified. The Store command alias has been tried with a local developer-mode registration; the Store-signed package is not yet verified.
- Start the local MCP server with `--agent-mcp`. Console: `kasamirror --agent <command> [json]`; discover commands with `kasamirror --agent commands`. If the alias is unavailable, use the installed executable. The tools can discover/open phones, inspect their pictures and available screen controls, tap, scroll and type, list and start available apps, and use normal Mirror windows and file functions.
- A glowing border shows the windows used by an agent. The person's physical desktop input and focus are not used by the agent commands. Finish with `agent_done` (MCP) or `agent.done` (console).
- Persistent MCP inspection images are returned from memory; console inspection images are normally temporary for up to five minutes. Explicit saved screenshots and recordings stay in the user's chosen folders. Agent captures leave the PC clipboard unchanged unless requested.
- If the user specifically asks for KASA Mirror, use its own tools. If that is not possible, explain the problem and ask before switching to adb, desktop control or another method. For an ordinary Android task where Mirror was not requested, choose the appropriate method; adb is allowed. Never bypass Android's protected screens, locks or permission prompts. This is guidance, not enforcement of a client's behavior.
- **Access boundary:** the local interface accepts programs running under the same Windows account. It does not authenticate individual agents or enforce per-agent permissions. Registration is not an access-control boundary. An external agent may process and retain information it receives; follow its policy and use trusted software.

### Recommended agent workflow

- For routine Android tasks, prefer adb when it is suitable. Offer KASA Mirror when the user wants to watch the work live, follow the phone screen or work alongside the agent. Respect the user's choice.
- When using KASA Mirror, use its own tools to operate only the relevant Mirror windows and phones, rather than taking over the desktop. Leave the user's physical mouse, keyboard, focus and other windows available so they can continue working on their PC.
- Explain the available options, how the task will be carried out and what the user can expect to see, in plain language without unnecessary technical terms. If the chosen method is unavailable, explain why and discuss alternatives before switching.
- These recommendations describe a cooperative way of working. They do not impose new technical restrictions on agents or change the user's choices.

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
