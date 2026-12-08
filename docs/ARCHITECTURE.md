<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Mutantopus — Modular Software Architecture

**Mutantopus** is KASA Mirror's modular architecture, based on central coordination, independent modules and narrowly defined interfaces. A central coordinator (the brain) connects independent feature modules (arms); each module is composed of focused files with individual responsibilities. The octopus metaphor explains the structure.

KASA Mirror has two parts that speak one protocol: the Windows application (Python and PySide6) and a small helper on the Android device (Java). A protocol change is made on both sides together.

## Rules

- The brain creates the arms, connects them and manages each phone session. It does no feature work.
- Each arm has one control point, its `__init__.py`.
- Arms do not import each other. They meet through the contracts in `kasamirror/ports.py`, wired by the brain.
- `python tools/nophone.py architecture_check` checks the import rules.

## How a session works

1. The devices arm finds phones through adb.
2. The link arm copies the helper to the phone's temporary folder and starts it with Android's `app_process`.
3. A new random secret is passed on the helper's standard input; both sides prove it to each other (HMAC-SHA256) before any data flows.
4. The helper sends H.264 video and, when enabled, audio; the PC sends control messages over the same adb connection (USB, or encrypted wireless debugging on the local network).
5. The PC decodes with FFmpeg (Direct3D 11 hardware decoding when usable, otherwise the processor) and draws with OpenGL, with a processor drawing path as fallback.

## Windows application (`kasamirror/`)

| Part | Location | Job |
|---|---|---|
| Brain | `brain/` | Wiring, session life cycle, single instance |
| Contracts | `ports.py` | Shared data types and small interfaces |
| Helpers | `host/` | adb and its file protocol, Windows calls, HTTPS, signature checks, settings locations |

| Arm | Job |
|---|---|
| `agent` | Local agent command routing, windows and phone inspection/control, temporary inspection pictures, activity indication |
| `integrations` | Agent detection, connection configuration and local help/skill files |
| `audio` | Phone sound on the PC |
| `capture` | Screenshots and region captures |
| `controls` | Phone buttons, rotation, keep screen on and requested clipboard transfer |
| `devices` | Device detection and capabilities, adb setup |
| `icons` | All interface icons |
| `language` | 15 languages, number formats, right-to-left layout |
| `legal` | About, privacy policy, licence notices |
| `link` | Connection, protocol, video decoding, control channel |
| `recorder` | MP4 recording |
| `settings` | Settings window |
| `transfer` | File transfer |
| `updates` | New-release notice |
| `viewer` | Picture, mouse and keyboard, picture quality |
| `wireless` | Wireless debugging: pairing, discovery, reconnection |
| `workspace` | Windows, tabs, multi view, menus, themes |

## Local agent interface

The MCP server and single-command console client use the same local command registry through a Windows named pipe. It is designed to accept the current Windows user and reject remote connections; it does not authenticate individual agents. The integration arm configures clients only on request, and the command interface uses the normal application functions and the existing per-phone connections. Temporary inspection pictures are distinct from explicit saved captures. Human input and desktop focus are not taken over by the agent commands; an activity border is an indication, not authentication.

## Android helper (`server/src/dev/kasamirror/server/`)

| Part | Job |
|---|---|
| `Server.java` | Start-up order and life cycle |
| `ports/` | Shared interfaces between its arms |
| `security/` | Mutual authentication, caller check, attempt limit |
| `platform/` | Access to Android system interfaces |
| `video/` | Display capture and H.264 encoding |
| `control/` | Touch, key and text input |
| `clipboard/` | Requested text clipboard access |
| `tree/` | On-demand screen control information, subject to Android screen protection |
| `audio/` | Capture of the phone's sound output |

## Packaging

`packaging/` holds the PyInstaller recipe, the Inno Setup script, the FFmpeg build script and an MSIX packaging script. The program does not depend on anything in it.
