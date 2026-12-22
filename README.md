<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

<div align="center">
  <img src="docs/branding/kasa-mirror.svg" width="112" height="112" alt="KASA Mirror logo" />
  <h1>KASA Mirror</h1>
  <p><strong>Your Android device on your Windows desktop.</strong></p>
  <p><strong>Free &amp; Open Source · No Accounts · No Ads · No Tracking</strong></p>
  <p>Mirror and control it over USB or encrypted local Wi-Fi, manage several phones together and copy files.</p>
  <p><sub>Latest version: <a href="https://github.com/kasa-family-apps/kasa-mirror/releases/latest">1.2.0</a> (version 1.3.0 is not released yet). An Android screen mirroring and control app for Windows; it is not related to TP-Link Kasa smart-home products.</sub></p>
  <p>
    <img src="docs/branding/badge-free.svg" width="151" height="28" alt="Free and open source" />
    <img src="docs/branding/badge-license.svg" width="132" height="28" alt="GPL-3.0-or-later" />
    <img src="docs/branding/badge-windows.svg" width="105" height="28" alt="Windows x64" />
    <img src="docs/branding/badge-languages.svg" width="108" height="28" alt="15 languages" />
  </p>
  <p><a href="#download">Download</a> · <a href="#see-it-in-action">See&nbsp;it&nbsp;in&nbsp;action</a> · <a href="FEATURES.md">All&nbsp;features</a> · <a href="GALLERY.md">Screenshots</a><br />
  <a href="AGENTS.md">AI&nbsp;agents</a> · <a href="FAQ.md">FAQ</a> · <a href="https://kasa-family-apps.github.io/kasa-mirror/privacy/">Privacy&nbsp;policy</a> · <a href="#source-code">Source&nbsp;code</a></p>
</div>

<p align="center"><img src="images/01-control-center-three-phones.png" width="100%" alt="KASA Control Center beside three mirrored phones" /></p>

*Galaxy S22 Ultra is a real phone. Pixel 9 Pro, Xiaomi 15, OnePlus 13 and Galaxy S25 are simulated demo devices; the pictures do not show tests on those models.*

## Free and open source

KASA Mirror is **free and open source**: the complete source code is in this repository under the **GPL-3.0-or-later** licence. Every feature is available to everyone.

- **No accounts:** nothing to sign up for or sign in to.
- **No ads:** no advertising and no paid features.
- **No tracking:** no analytics, no telemetry and no developer server. Mirror's own transfers are local. External AI agents may process the information they receive under their own privacy policies.

## Download

### Microsoft Store

<a href="https://apps.microsoft.com/detail/9NQK6K1V4JB3"><picture><source media="(prefers-color-scheme: dark)" srcset="https://get.microsoft.com/images/en-us%20light.svg"><img src="https://get.microsoft.com/images/en-us%20dark.svg" alt="Get KASA Mirror from Microsoft" width="161" height="44"></picture></a>

**Recommended** · Digitally signed · Automatic updates

<https://apps.microsoft.com/detail/9NQK6K1V4JB3>

KASA Mirror is available in the Microsoft Store (64-bit Windows 11). It is free and needs no account. The Store signs its own package after certification and keeps it up to date.

### Standalone installer

**[Download KASA-Mirror-Setup.exe](https://github.com/kasa-family-apps/kasa-mirror/releases/latest/download/KASA-Mirror-Setup.exe)** (unsigned; direct download)

A standalone installer, `KASA-Mirror-Setup.exe`, is also available on [GitHub Releases](https://github.com/kasa-family-apps/kasa-mirror/releases/latest), with the same version and features as the Store edition. It is **unsigned**, so Windows cannot confirm who published it and may show a security warning. Read the warning, compare the SHA-256 checksum listed in the release notes, and do not run the file if it differs or if you did not download it from this repository (see [Code signing](#code-signing)).

You do not need Python, Java or the Android SDK.

## See it in action

### Several phones, in one window or many

A tab per phone, a multi view that shows them side by side, or separate windows.

![Five frameless phone windows joined into one row](images/04-five-phones-frameless-joined.png)

### Magnetic windows

Separate phone windows snap to each other, to monitor edges and to other programs' windows. Joined phone windows move together. Hold **Shift** while dragging to detach a window.

<p align="center"><img src="docs/media/animations/kasa-mirror-magnet-effect-blue-arc.webp" width="560" alt="Two phone windows joining with the Blue Arc effect" /></p>

*One real phone and one simulated demo device.*

### Copy files

Copy files between the PC and a phone, or from one phone to another, with two panels, eight file views, drag and drop and a SHA-256 check of every copy.

![File transfer between the computer and a phone](images/06-file-transfer.png)

*The phone shown is a simulated demo device.*

### Connect by cable or Wi-Fi

Pair with a QR code or a six-digit code over Android's encrypted wireless debugging.

### Screenshots and recording

Capture one phone, a region of its picture, or all mirrored phones in one picture or one silent video.

![One picture of all mirrored phones](docs/media/animations/kasa-mirror-screenshot-all.webp)

### Themes and settings

Four themes (Retro Walnut 98 is the default) or follow Windows, and 15 languages.

<p align="center"><img src="docs/media/animations/kasa-mirror-themes-four.webp" width="560" alt="The device list in four themes" /></p>

**[All 18 animations, one feature each](ANIMATIONS.md)** and **[all screenshots](GALLERY.md)** are on separate pages. The complete list, with every option and limitation, is in [FEATURES.md](FEATURES.md).

## Coming in 1.3.0 (not released yet)

Version 1.3.0 is not released yet: its source is published, and the released version is 1.2.0 until 1.3.0 appears in the Microsoft Store. The pictures and animations on this page show version 1.3.0.

- **KASA Control Center:** a permanent tab for managing mirrored phones one by one or all together: screenshots, recording, sound, picture quality, rotation, screen and window look.
- **Flexible mirroring:** drag a ready device's card out of the main window, or open all ready phones in separate windows with one command.
- **Magnetic windows:** windows can also snap to other programs' windows; joined windows keep their arrangement when a phone rotates and close the gaps between them; optional visual and sound effects.
- **Frameless view:** a phone in a separate window with only its picture and a thin edge (Alt+B).
- **Dark phone screen:** on supported phones the phone's own screen goes dark while mirroring goes on.
- **APK install by drag and drop:** drop an APK file onto a phone's picture and confirm.
- **Group screenshot and group video:** all mirrored phones side by side in one picture or one silent MP4 file.
- **Improved:** the phone's screen can be kept on without changing phone settings; picture quality changes without interrupting mirroring; lossless screenshots are saved faster; simpler device management, help balloons that match the theme and easier access to saved files.

Details and limits are in [FEATURES.md](FEATURES.md).

## New in 1.2.0

- **Work alongside an AI agent:** add Mirror to supported agent programs already on your PC, inspect and control phones and use Mirror windows without taking over your physical mouse and keyboard. A glowing border identifies windows used during an agent task. See [AGENTS.md](AGENTS.md).
- **Text clipboard in both directions:** copy phone clipboard text on request, without background synchronization.
- **Clearer menus and picture quality:** synchronized menus and Settings, general quality and independent phone choices, improved window fitting.
- **Refreshed official app icon** and a standalone installer that closes its own windowless agent helpers during updates and removal.

## New in 1.1.0

Version 1.1.0 adds the following to version 1.0.0. The Microsoft Store edition and the standalone installer are the same version; the source is published as the tag `v1.1.0`.

- **Text size:** Settings > General offers 100, 105, 110, 115 or 120 % on top of Windows' own text size setting, applied at once; the phone picture is not affected. The program also follows a change of Windows' text size while it runs.
- **File window right-click menu:** Open, Open with, Cut, Copy, Paste, Rename, Delete, New folder and Properties. Cut removes an original only after every file of it has been copied and verified in the destination; Delete asks first (to the Recycle Bin on the PC, permanent on a phone).
- **Magnetic windows:** the main window can join the group of phone windows; resizing follows Windows' own behaviour (the dragged edge moves, the opposite edge stays, windows joined to the moving edge are carried along); the coloured join line follows Windows' window stacking.
- **Lock window ratio** is also in the View menu (it stays in Settings too).

## What you can do

| Feature | What it does |
|---|---|
| **Mirror and control** | Picture up to the phone's native resolution; click, drag, scroll and type from the PC; Back and Home on right and middle click. No app has to be installed on the phone |
| **Phone buttons** | Screen on/off, volume, rotate the phone's screen or only the picture on the PC, keep the phone's screen on without changing its settings, or darken it while mirroring goes on (supported phones) |
| **USB or wireless** | USB cable (Android 10+), or Android's encrypted wireless debugging on the same local network (Android 11+) with QR-code or six-digit pairing |
| **Several phones** | A tab per phone, separate windows or a multi view. Separate windows snap together and move and resize as a group; hold **Shift** while dragging to detach one |
| **Control Center** | One tab to manage the selected phone or all mirrored phones |
| **View** | Zoom from 25 % to 200 %, a 100 % view that aims to match the phone's physical screen size, full screen, frameless view for separate windows |
| **Picture quality** | General quality, Automatic or four fixed levels; each phone can follow the general choice or use its own override |
| **AI agents** | Local tools for phone and Mirror operations; see [AGENTS.md](AGENTS.md) |
| **Clipboard** | Copy text both ways on request; no continuous synchronization |
| **Phone sound** | Hear your phone through the PC speakers, where the device and app allow audio capture; no microphone access |
| **Screenshots** | Whole screen or a region, saved as PNG; manual captures also copy to the clipboard, agent captures leave it alone unless requested. All mirrored phones can be captured side by side in one picture |
| **Recording** | MP4 screen recording, with the phone's sound when it provides it; all mirrored phones together in one silent video |
| **File transfer** | Copies files between the PC and a phone, or from phone to phone through the PC: two panels, eight file views with image thumbnails, drag and drop, each copy verified with SHA-256; copying never deletes the source files |
| **App install** | Drop an APK file onto a phone's picture and confirm to install it |
| **Appearance** | Retro Walnut 98 (default), Retro Titanium 98, Light, Dark or follow Windows; KEIS (KASA Engraved Icon Set) interface icons drawn for KASA; 15 languages |
| **Update notice** | The standalone edition tells you about new releases without downloading or installing them automatically |

## Typical uses

- Reply to messages and use phone apps from your desk with a full keyboard.
- Show a phone screen in a presentation or a support session, or record it as a video.
- Copy photos and documents between a phone and a PC, or between two phones.
- Watch several phones in one window.

## Requirements

- 64-bit Windows (x86-64). Windows 11 is the confirmed platform; compatibility with Windows 10 and Windows on ARM is not established.
- Android devices: USB needs Android 10 (API 29) or newer (compatibility with Android 10 is not yet confirmed); wireless needs Android 11 or newer. See [compatibility notes](FEATURES.md#compatibility-notes) for other device types.
- USB: a cable and **USB debugging** (phone Settings > Developer options). Wireless: **Wireless debugging**, with both devices on the same local network.
- Google's adb. If the PC has no compatible copy, KASA Mirror offers to download it after you accept Google's licence.

## Limitations

- Android only; no iPhone or iPad. Android 9 and older and watches are not supported.
- One pointer only: no pinch or other multi-finger gestures.
- No remote access over the Internet.
- Content protected by Android or an app may appear black or silent.

See [features and limitations](FEATURES.md#limitations) and [compatibility notes](FEATURES.md#compatibility-notes).

## First use

1. On the phone, switch on **USB debugging** and connect the cable.
2. Start KASA Mirror. The phone appears on the **Devices** tab.
3. Accept **Allow USB debugging** on the phone.
4. Press **Mirror**, or double-click the card.

No app is installed on the phone. To mirror, KASA Mirror copies a small temporary helper file to the phone's temporary folder and runs it only while you mirror; the file stays in that folder afterwards.

Wireless instead: choose **Connect wirelessly** and pair with a QR code or a pairing code.

## Privacy

The same Windows account is the local access boundary; Mirror does not authenticate individual agents or provide per-agent permissions. Agent connections can return visible screen content, clipboard text, UI information and files. Client registration is not an access-control boundary. No AI account is linked, no provider credentials are requested, and Mirror does not contact AI providers. Use trusted software.

No analytics or telemetry and no developer server. Mirror's own transfers are local. External AI agents may process the information they receive under their own privacy policies. The application's only Internet connections are GitHub update checks in the standalone version and optional adb downloads from Google with your permission. Microsoft Store updates are managed separately by the Store. Read the [privacy policy](https://kasa-family-apps.github.io/kasa-mirror/privacy/) (also in the source as [English](kasamirror/assets/privacy/privacy.en.md) and [Turkish](kasamirror/assets/privacy/privacy.tr.md)).

## Source code

- The complete corresponding source of the released version 1.0.0 is the tag [`v1.0.0`](https://github.com/kasa-family-apps/kasa-mirror/tree/v1.0.0); the source of version 1.1.0 is the tag [`v1.1.0`](https://github.com/kasa-family-apps/kasa-mirror/tree/v1.1.0). The source of version 1.2.0 is the tag [`v1.2.0`](https://github.com/kasa-family-apps/kasa-mirror/tree/v1.2.0), and the source of version 1.3.0 is the tag [`v1.3.0`](https://github.com/kasa-family-apps/kasa-mirror/tree/v1.3.0). The main branch may contain later repository files.
- Licence: [LICENSE](LICENSE) (GNU General Public License, version 3 or later).
- Third-party components and their licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the folder [licenses](licenses).
- Building the program from source with free tools, the manual build workflow, and replacing the Qt and FFmpeg libraries: [BUILDING.md](BUILDING.md).
- The KASA name and logos are not covered by the code licence: [TRADEMARKS.md](TRADEMARKS.md).

## Code signing

KASA Mirror applied to the free code-signing programme of the [SignPath Foundation](https://signpath.org). The application was declined on 3 December 2026 (insufficient public recognition). No paid code-signing service will be used.

- **Microsoft Store edition:** the Store signs its own package after certification. This is the recommended way to install KASA Mirror.
- **Standalone installer:** `KASA-Mirror-Setup.exe`, built from the tagged source in this repository with `packaging/build_installer.ps1`, is **unsigned**. It is never presented as signed; Windows SmartScreen may show a warning because the publisher cannot be verified; take it seriously. Compare the SHA-256 checksum published with the release, and do not run the file if it differs. Third-party libraries (Qt/PySide6, Python, FFmpeg, OpenSSL and the Microsoft runtime) are included as published by their upstream projects and are not signed by this project.
- **Team roles:** KASA Mirror has one maintainer, Emre Doğan (KASA Family Apps), who is author, reviewer and approver. There are no other committers.
- **Security:** multi-factor authentication is used for GitHub.
- **Privacy policy:** [KASA Mirror privacy policy](https://kasa-family-apps.github.io/kasa-mirror/privacy/). The program has no account, advertising or telemetry. The standalone edition's update check only asks GitHub for the latest release number and can be switched off in the settings.

## Licence

KASA Mirror is free, with every feature available to everyone. The code is licensed under **GPL-3.0-or-later** ([LICENSE](LICENSE)). Third-party components keep their own licences ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).

KEIS (KASA Engraved Icon Set) is owned by KASA Family Apps. The icon code published with KASA Mirror is covered by GPL-3.0-or-later, and KEIS ownership adds no restriction to the rights the GPL grants in that code. Unpublished parts of the shared KEIS library remain private; they are not needed to build KASA Mirror. Licence rights already granted remain unaffected.

The KASA name and logos are not covered by the code licence and are handled separately ([TRADEMARKS.md](TRADEMARKS.md)); no trademark registration is claimed.

## Documentation

| For | Document |
|---|---|
| Everything the program does | [FEATURES.md](FEATURES.md) |
| Features in motion | [ANIMATIONS.md](ANIMATIONS.md) |
| Screenshots | [GALLERY.md](GALLERY.md) |
| Common questions and problems | [FAQ.md](FAQ.md) |
| AI assistants and coding agents | [AGENTS.md](AGENTS.md) |
| Building from source | [BUILDING.md](BUILDING.md) |
| Support and security reporting | [SUPPORT.md](SUPPORT.md) · [SECURITY.md](SECURITY.md) |
| Licence, third-party components, name and logos | [LICENSE](LICENSE) · [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) · [TRADEMARKS.md](TRADEMARKS.md) |

Developer: Emre Doğan · Support: kasafamilyapps@gmail.com
