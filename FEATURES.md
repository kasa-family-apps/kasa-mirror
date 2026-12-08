<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# KASA Mirror — Features

KASA Mirror shows the screen of an Android device in a window on a Windows PC and lets you control it with the mouse and keyboard, over a USB cable or over your local Wi-Fi network.

**Free & Open Source · No Accounts · No Ads · No Tracking**

Features and usage guide for **KASA Mirror 1.2.0**. Version 1.2.0 is available as the [standalone Setup on GitHub](https://github.com/kasa-family-apps/kasa-mirror/releases/tag/v1.2.0). Version 1.2.0 is also available in the [Microsoft Store](https://apps.microsoft.com/detail/9NQK6K1V4JB3). See [compatibility notes](#compatibility-notes) for device and platform limits.

## Contents

- [Requirements](#requirements)
- [Connecting a device](#connecting-a-device)
- [Picture](#picture)
- [Mouse and keyboard](#mouse-and-keyboard)
- [Phone controls](#phone-controls)
- [AI agents](#ai-agents)
- [Several phones](#several-phones)
- [Windows and view](#windows-and-view)
- [Phone sound](#phone-sound)
- [Screenshots](#screenshots)
- [Screen recording](#screen-recording)
- [File transfer](#file-transfer)
- [Menus, toolbar and shortcuts](#menus-toolbar-and-shortcuts)
- [Settings](#settings)
- [Themes and languages](#themes-and-languages)
- [Installing, updating and uninstalling](#installing-updating-and-uninstalling)
- [Privacy and connection protection](#privacy-and-connection-protection)
- [Price and licence](#price-and-licence)
- [New in 1.1.0](#new-in-110)
- [Limitations](#limitations)
- [Compatibility notes](#compatibility-notes)

## Requirements

| | |
|---|---|
| Computer | 64-bit Windows (x86-64); see [compatibility notes](#compatibility-notes) |
| Android device | Android devices. USB needs Android 10 (API 29) or newer; compatibility with Android 10 is not yet confirmed (see [compatibility notes](#compatibility-notes)) |
| USB connection | USB cable; **USB debugging** switched on in the phone's Developer options; the phone's "Allow USB debugging" prompt accepted |
| Wireless connection | Android 11 (API 30) or newer; **Wireless debugging** switched on; phone and PC on the same local network |
| Google adb | A compatible adb that is already on the PC is used. Otherwise KASA Mirror can download Google's Android SDK Platform-Tools after you accept Google's licence |
| On the phone | No app to install. A small helper file is copied to the phone's temporary folder and runs while you mirror; the file stays in that folder |
| Other software | No separate Python, Java or Android SDK installation is needed |
| Account | None |

## Connecting a device

### Device list

- Connected devices are found automatically; each has a card with its name, kind, model, connection (USB, Wi-Fi, or USB and Wi-Fi) and state.
- States shown: ready, mirroring, USB debugging approval needed, offline, waiting for permission, no permission, not supported (with the reason: Android too old, no screen to mirror, or a watch).
- **Mirror** button or double-click opens a device; **Show** brings an already mirrored one to the front.
- **Mirror all** and **Multi view** appear when two or more devices are ready.
- A phone connected by USB and Wi-Fi at the same time is shown as one card, and USB is preferred. An open connection is kept.
- **×** removes a card from the list for the current session and closes its view. Nothing is forgotten; the card returns when the device really reconnects.
- **Refresh** reads the devices again, asks adb to reconnect offline connections and clears dead or duplicate entries. It also brings back a card you removed if that device is still reachable. It does not restart active mirroring, sound or recording.
- A Wi-Fi connection that is already offline when the program starts is not listed; a phone that drops while the program is running stays listed as offline and becomes ready again when it returns.
- If a mirrored phone disappears for a few seconds, only its own view is closed; the others continue.

![The device list with a phone mirrored beside it](images/01-theme-retro-walnut-98.png)

*KASA Phone A–D are simulated demo devices.*


### Connection setup (adb)

- If no compatible and trusted adb is found, Setup and the application offer to download Google's Platform-Tools. You can say "Not now" and do it later.
- The download starts only after you accept Google's Android SDK License Agreement. It comes from Google's download server over HTTPS validated by Windows.
- Before use, the download is checked (size, checksum from Google's catalogue, Google LLC digital signature) and unpacked with safety limits. A failed update keeps the previous copy.
- Other adb installations on the PC are not changed.

### Wireless connection (Android 11 and newer)

- Uses Android's encrypted **Wireless debugging**, with the phone and the PC on the same local network.
- **Pair with a QR code**: the code is created only when you ask, is valid for 120 seconds, and can be renewed or cancelled.
- **Pair with a six-digit code**: choose a phone that is showing a pairing code, or type the address and code shown on the phone.
- **On this network**: shows phones with Wireless debugging switched on, their remembered names and whether they were paired with this PC; connect, refresh, or connect by address.
- Phones that were paired with this PC can be reconnected automatically when they reappear on the network. Nothing is mirrored until you choose to.
- Only private or link-local (IPv4) addresses are accepted. There is no relay or cloud service.
- QR pairing and automatic discovery need an adb that can search the local network; the pairing-code route with a typed address remains available without it.

![Settings: connected devices, QR code pairing and pairing code](images/13-wireless-qr-and-code-pairing.png)

More animations: [Wireless pairing screens](ANIMATIONS.md#wireless-pairing-screens)


## Picture

- Up to the phone's native resolution; the picture follows the phone when it rotates.
- H.264 video. The program requests up to 60 frames per second at about 16 Mbit/s; the rate actually reached depends on the phone, the PC and the connection. If a phone's encoder refuses a size, a smaller one is tried.
- Video is decoded by the graphics hardware (Direct3D 11) when it passes the program's own check, otherwise by the processor.
- Drawn by the graphics card (OpenGL 3.3) with Lanczos scaling, with a processor path as fallback.
- **Picture quality:** general quality or a per-phone override: Automatic, Full, High (longest side 1920), Medium (1280), Low (960). A phone can follow the general setting again. General changes apply to connected phones that follow it; only the connection whose stream size changes restarts. Automatic adapts to the displayed picture and available performance.
- The status line shows resolution, frames per second and latency.

## Mouse and keyboard

| On the PC | On the phone |
|---|---|
| Left click, drag | Touch, swipe |
| Right click, or Esc | Back |
| Middle click | Home |
| Mouse wheel (vertical and horizontal) | Scroll |
| Typing | Text input |
| Ctrl+V | Paste the PC clipboard text into the phone |
| Ctrl+C / Ctrl+X | Copy or cut selected text in a phone app and bring new clipboard text to the PC, if supported |
| Ctrl+A, Ctrl+C, Ctrl+X, Ctrl+Y, Ctrl+Z | The same editing commands on the phone |
| Enter, Backspace, Delete, Tab, Insert, arrows, Home, End, Page Up, Page Down | The same keys on the phone |

- Long text and characters that cannot be typed as key presses are sent through the phone's clipboard and pasted; **this replaces what was on the phone's clipboard**.
- Alt key combinations are shortcuts of the program and are not sent to the phone.

- The Device menu can bring the phone's clipboard text to the PC on demand. No automatic clipboard synchronization.

## Phone controls

- Screen on/off (power button), volume down, volume up.
- Rotate the phone's screen left or right. This changes the phone's rotation settings; the earlier values are restored when the connection permits, and **Turn auto-rotate back on** restores them by hand.
- Rotate only the picture on the PC, without rotating the phone.
- **Keep the phone's screen on** (all connected phones; not offered for TV, car and watch devices): lengthens the screen timeout and restores the earlier value afterwards. Values you change yourself are respected, and you are told if a phone refuses. The lock screen is not changed.

## AI agents

- Use the Devices page or Settings to detect supported agent programs already on the PC and add or remove Mirror's local tool registration. No account link, provider login, API key or agent installation is required by Mirror. Agents can inspect and control phones and Mirror windows, list and open available apps, and use normal file and capture functions without taking over physical desktop input. Active windows have a glowing border.
- Protected screens are not returned by the screen tree; password field text is omitted from tree results. This does not hide all visible or clipboard information.
- The local interface accepts programs under the same Windows account; client registration is not a permission system. An external agent may process the information it receives through its own service. See [AGENTS.md](AGENTS.md) for verified clients and data handling.

## Several phones

- Each phone has its own tab and independent connection. The program sets no fixed limit on the number; the practical limit depends on the PC, the USB ports and the network.
- **Separate window**: from the tab menu, or by dragging a tab or a multi view header out of the main window. Drag the window back onto the main window to rejoin. The connection, sound and a running recording continue. While you drag, a small live picture of the phone follows the pointer.
- **Multi view**: all phones in one grid (two side by side; three or four in a 2×2 grid; five or six in 3×2, and so on). Drag the headers to reorder (the order is remembered), focus one phone, reset the layout. The selected phone receives the shortcuts and is the one you hear. Zoom steps apply to all phones shown.

![Multi view with four phone views](images/09-multi-view-four-phones.png)

![Phones in separate windows](images/10-four-separate-phone-windows.png)

<p align="center"><img src="docs/media/animations/kasa-mirror-multi-view-focus-one-phone.webp" width="560" alt="Multi view: focus one phone" /></p>

*KASA Phone A–D are simulated demo devices.*

More animations: [Drag a tab into its own window](ANIMATIONS.md#drag-a-tab-into-its-own-window) · [Multi view: reorder phones](ANIMATIONS.md#multi-view-reorder-phones)


## Windows and view

- Zoom from 25 % to 200 % in steps of 25 %. **100 % aims to match the phone's physical screen size on your monitor**, using the display dimensions reported by Windows and the phone or entered by hand. If a reported size is wrong or missing, type the diagonals in inches to calibrate. With the ratio locked, the phone picture fits the remembered window; screen size and window limits can still leave space.
- **Fit to screen** and **full screen** (F11; leave with Esc, F11 or the on-screen button).
- **Lock window ratio** keeps the phone's shape while resizing (on by default).
- A picture larger than the window is moved with **Space + drag** or **Space + wheel** (Shift for sideways). A small on-screen helper explains this and can be switched off.
- **Magnetic windows**: separate phone windows snap to each other and to screen edges, and linked windows move and resize together. Hold **Shift** while dragging to separate them.
- Window positions and sizes are remembered, and windows are brought back into view when monitors change.
- Closing the main window ends the program, including its other windows; if a file copy is running, you are asked first.
- One instance of the program runs per user; starting it again brings the window to the front.

![Two linked phone windows](images/11-two-linked-phone-windows.png)

![Phone windows next to each other and the View menu](images/08-magnetic-windows-view-menu.png)

<p align="center"><img src="docs/media/animations/kasa-mirror-magnetic-windows-snap-two-phones.webp" width="560" alt="Magnetic windows: snap together" /></p>

*KASA Phone A–D are simulated demo devices.*

More animations: [Snap more windows](ANIMATIONS.md#snap-more-windows) · [Move snapped windows together](ANIMATIONS.md#move-snapped-windows-together) · [Shift + drag to separate](ANIMATIONS.md#shift--drag-to-separate) · [Resize snapped windows together](ANIMATIONS.md#resize-snapped-windows-together) · [Drag a window back into the app](ANIMATIONS.md#drag-a-window-back-into-the-app) · [Return a snapped group to the app](ANIMATIONS.md#return-a-snapped-group-to-the-app)

More animations: [Zoom and fit](ANIMATIONS.md#zoom-and-fit) · [Space + drag to pan](ANIMATIONS.md#space--drag-to-pan) · [Rotate the phone screen](ANIMATIONS.md#rotate-the-phone-screen)


## Phone sound

- Plays what the phone is playing on the PC's speakers. **The microphone is never used.**
- On by default, switchable per phone; only the phone in front (or selected in multi view) is heard.
- Audio capture is available on compatible Android 11 or newer devices and apps; see [compatibility notes](#compatibility-notes).
- Where Android refuses to start sound capture while nothing of the helper is on screen (Android 11), the helper briefly opens a see-through system screen on the phone and closes it again.
- If a phone or an app does not allow its sound to be captured, picture and control continue.

## Screenshots

- **Whole screen** (Alt+P) or **region** (Alt+S), taken at the phone's full resolution.
- Region selection happens over the picture: drag to select, Enter for the whole screen, Esc or right click to cancel; the selected size is shown. A rotated view is respected.
- Manual captures are copied to the PC clipboard **and** saved as PNG. Requested agent captures leave the PC clipboard alone unless requested. Saved captures use a PNG file named with the device name, date and time. Default folder: `Pictures\Screenshots`; changeable.
- A notice says what actually succeeded; click it to show the file in File Explorer.

<p align="center"><img src="docs/media/animations/kasa-mirror-capture-screen-region.webp" width="300" alt="Capture a region" /></p>

More animations: [Take a screenshot](ANIMATIONS.md#take-a-screenshot)

## Screen recording

- Records a phone's screen to an **MP4** file (H.264 video; AAC audio when the phone provides its sound). The phone's encoded streams are written without re-encoding. If no sound arrives, the recording continues without sound.
- Recording sound does not depend on whether you are listening live.
- The same device and app compatibility limits as for [phone sound](#phone-sound) apply to audio in recordings.
- If the picture size changes (for example on rotation), recording continues in a new file.
- The file is completed when you stop, disconnect or close the program; it is written in parts of about one second, so that an interrupted file is designed to play up to the last completed part.
- A red recording indicator shows the time. A notice on completion opens the file's location. Default folder: `Videos`; changeable.

More animations: [Record to MP4](ANIMATIONS.md#record-to-mp4)

## File transfer

- Two-panel window: this computer and a phone, or **two phones** (data passes through the PC). A phone must be on at least one side.
- Copy with **To phone** / **To PC**, by dragging between the panels, by dragging from File Explorer onto a panel, or by dropping files **onto a phone's picture** (they go to that phone's drop folder, Downloads by default). Files on the PC side can also be dragged out to File Explorer.
- Several files and whole folders; a queue; progress, speed, time left and cancel.
- Name conflicts: **Keep both** (default), **Replace** or **Skip**, optionally for all following conflicts.
- Free space is checked first; each file is copied to a temporary name and verified with SHA-256 before it takes its final name.
- Copy leaves the source in place. Cut removes the original only after successful verified transfer; Delete asks for confirmation.
- Drives of the PC and the phone's internal storage; access refused by Android is reported.
- Address bar with clickable path, up and refresh buttons; item and selection counts with size.
- Eight views per panel, remembered: extra large, large, medium and small icons, list, details (default), tiles, content. Details columns: name, date modified, type, size (plus date created and accessed on the PC), sortable with folders first.
- Thumbnails for JPEG, PNG and BMP pictures up to 12 MB and 80 megapixels, only for visible items; kept in memory and never saved to disk.
- Menu entries: **File transfer…**, **Pick files from this phone…**, **Send files to this phone…**
- Works over USB and over a local wireless connection.

| | |
|---|---|
| ![File transfer between the computer and a phone](images/05-file-transfer-pc-to-phone.png)<br>This computer and a phone | ![File transfer between two phones](images/06-file-transfer-phone-to-phone.png)<br>Two phones |
| ![File transfer with picture thumbnails](images/07-file-transfer-photo-thumbnails.png)<br>Picture thumbnails | ![File transfer in the content view](images/12-file-transfer-content-view.png)<br>Content view |

All eight views are shown in the animation below.

![Drag files: PC to phone](docs/media/animations/kasa-mirror-drag-and-drop-files-pc-to-phone.webp)

![File views](docs/media/animations/kasa-mirror-file-transfer-view-modes.webp)

More animations: [Drag files: phone to PC](ANIMATIONS.md#drag-files-phone-to-pc) · [Drag files: phone to phone](ANIMATIONS.md#drag-files-phone-to-phone) · [Copy files with buttons](ANIMATIONS.md#copy-files-with-buttons) · [Copy a folder and files](ANIMATIONS.md#copy-a-folder-and-files) · [Drop a file onto the phone screen](ANIMATIONS.md#drop-a-file-onto-the-phone-screen)

## Menus, toolbar and shortcuts

**Menus**

- **View:** fit, full screen, zoom, current phone quality, picture rotation, multi view, focus, layout reset, separate window, ratio lock and physical size.
- **Device:** devices, wireless pairing, refresh, audio and volume, phone screen and rotation, phone clipboard, keep screen on, connection settings and close tab.
- **Capture:** screenshots, region capture, recording and capture folders.
- **Files:** transfer, send files, PC and phone folder choices.
- **Settings:** language, theme, text size, general picture quality, AI agents, updates, reset preferences and About.

Shared settings stay in step with Settings; per-phone choices remain separate.

**Toolbar** (on each phone): screen on/off, volume down, volume up, rotate left, rotate right, screenshot, region screenshot, phone sound, record/stop. In a very narrow window the remaining buttons move into a **More** button.

**Shortcuts**

| Shortcut | Action |
|---|---|
| Alt+F | Fit to screen |
| Ctrl+= / Ctrl+- | Zoom in / out |
| Alt+G | Reset zoom |
| F11 | Full screen |
| Alt+L | Lock window ratio |
| Alt+P | Screenshot |
| Alt+S | Region screenshot |
| Alt+Left / Alt+Right | Rotate the phone's screen |
| Alt+Shift+Left / Alt+Shift+Right | Rotate only the picture on the PC |
| Ctrl+W | Close the phone tab |
| Ctrl+, | Settings |

## Settings

- **General**: language, theme, lock window ratio, scrolling help, real screen size of monitor and phone, default picture quality, phone sound per phone, reset preferences to defaults (asks first; keeps your files, wireless pairings and permissions).
- **Files and recordings**: screenshot folder, video folder, computer folder for the transfer window, drop folder for each phone.
- **Connection**: keep phone screens on; connected device cards with mirror, show, mirror all, multi view, remove and refresh; wireless pairing by QR code or code and the network list.
- **Updates**: automatic checks on or off, daily or weekly at a chosen time, last result, **Check now**.
- **AI agents:** manage client registrations and rescan without changing settings.
- **About**: version, developer, licence, contact, privacy policy, third-party licences and release notes.

## Themes and languages

- Themes: **Retro Walnut 98** (default), **Retro Titanium 98**, **Light**, **Dark**, **Use Windows setting**.
- Interface icons from KEIS (KASA Engraved Icon Set), drawn for KASA. The program follows the Windows text size setting. Windows' own dialogs and some standard message symbols look as Windows and Qt draw them.
- **15 languages**: English, Turkish, German, French, Spanish, Italian, Brazilian Portuguese, Polish, Dutch, Russian, Arabic (right-to-left layout; the phone picture is not mirrored), Japanese, Korean, Simplified Chinese, Indonesian.
- First start uses the language chosen in Setup, otherwise the Windows display language, otherwise English. Languages can be changed while the program is running; language names and number formats follow the chosen language.
- The privacy policy is available in English and Turkish; other languages show the English text.

| | |
|---|---|
| ![Retro Walnut 98 theme](images/01-theme-retro-walnut-98.png)<br>Retro Walnut 98 | ![Retro Titanium 98 theme](images/02-theme-retro-titanium-98.png)<br>Retro Titanium 98 |
| ![Light theme](images/03-theme-light.png)<br>Light | ![Dark theme](images/04-theme-dark.png)<br>Dark |

![Settings: language, theme, window options and picture quality](images/14-general-settings.png)

<p align="center"><img src="docs/media/animations/kasa-mirror-switch-between-four-themes.webp" width="560" alt="The device list in four themes" /></p>


## Installing, updating and uninstalling

- **Download:** the Microsoft Store is the main distribution and update channel (KASA Mirror is available there). A standalone installer (`KASA-Mirror-Setup.exe`, unsigned, with the same version and features) is also available on GitHub Releases. See [Download](README.md#download).
- The Setup, `KASA-Mirror-Setup.exe`, is one file. Designed for per-user installation without administrator elevation; see [compatibility notes](#compatibility-notes). Setup offers 15 languages, an optional desktop shortcut and an optional adb download step.
- If a copy installed for all users already exists, Setup asks before installing beside it.
- Scripted installation is possible; it downloads nothing unless you explicitly request the adb download.
- **Standalone update notice:** checks for new releases automatically (daily by default) or on demand. It does not download or install updates.
- For the Microsoft Store edition, updates are managed by the Store instead of GitHub.
- Uninstall from Windows Settings > Apps. The app's own settings, caches, temporary files, licence acceptance record and downloaded adb are deleted with it. Screenshots, recordings and copied files are not deleted; other adb installations and adb keys are not touched. The Setup and Microsoft Store editions keep separate data areas; removing one does not remove the other edition's data.

## Privacy and connection protection

- No account, no advertising, no analytics or telemetry, and no developer server or cloud service.
- Mirror's own transfers are local. External AI agents may receive and process information, including through their own remote services. The same Windows account is the local access boundary; connection management is not a separate permission system.
- The application's only Internet connections are GitHub update checks in the standalone edition and optional adb downloads from Google with your consent. Store-managed updates are separate.
- For each mirroring session the PC and the phone helper prove to each other that they know a new random secret (HMAC-SHA256); the secret is not placed on a command line.
- Wireless connections stay on your local network and use Android's encrypted wireless debugging; unencrypted network adb is not used.
- Android's USB debugging prompts and protected-content limits are not bypassed.
- Details: the privacy policy in *Settings > About*.

## Price and licence

- Free of charge, with every feature available to everyone; no advertising and no paid features.
- Open source under **GPL-3.0-or-later**. Third-party components keep their own licences, listed in `THIRD_PARTY_NOTICES.md`. The KASA name, including "KASA Mirror", and the logos are not covered by the code licence and are handled separately; no trademark registration is claimed.
- KEIS (KASA Engraved Icon Set) is owned by KASA Family Apps. The icon code published with KASA Mirror is covered by GPL-3.0-or-later, with no added restriction. Unpublished parts of the shared KEIS library remain private. Licence rights already granted remain unaffected.

## New in 1.1.0

These changes are part of version 1.1.0, in the Microsoft Store edition and the standalone installer; the source is the tag `v1.1.0`. Later changes of version 1.2.0 are described in the sections above.

- **Text size:** Settings > General offers 100, 105, 110, 115 or 120 % on top of Windows' own text size setting. It is applied at once, saved, and does not touch the phone picture. The program also follows a change of Windows' text size (and of screen resolution and scaling) while it runs.
- **File transfer right-click menu:** Open, Open with, Cut, Copy, Paste, Rename, Delete, New folder and Properties, for the PC and for phones. A phone's file is opened from a read-only temporary copy on the PC. **Cut** removes an original only after every file of it was written and verified in the destination (a cancelled, failed or partly skipped copy keeps the original). **Delete** always asks first: on the PC it goes to the Recycle Bin, on a phone it cannot be undone. Nothing is replaced silently. Copying itself still never deletes anything.
- **Magnetic windows:** the main window can join the group of phone windows. With **Lock window ratio** on, a joined group is resized as one piece, in proportion; with the lock off, resizing follows Windows' own behaviour: the dragged edge or corner moves, the opposite one stays, and windows joined to the moving edge are carried along (the animations on the animations page show the 1.0.0 behaviour). The coloured join line follows Windows' window stacking, so windows above the group cover it.
- **Lock window ratio** is also in the View menu, and stays in Settings; both show the same setting.

## Limitations

- 64-bit Windows (x86-64) and Android devices only; iPhone and iPad are not supported.
- Android 9 and older and watches are not supported. Wireless needs Android 11 or newer.
- One pointer only: no pinch or other multi-finger gestures.
- No app installation to the phone, no phone camera or microphone streaming, no game controller support.
- No option to keep mirroring with the phone's screen switched off, and no selection of a secondary or virtual display.
- Video is H.264 only; there are no settings for bit rate or frame rate.
- Connections are local (USB or the same network); there is no remote access over the Internet.
- Screens and sound that Android or an app protects (for example some banking or protected video apps) may appear black or silent.
- Phone files cannot be dragged straight out of the transfer window into File Explorer; copy them to a PC folder instead.
- Performance (frame rate, latency, number of phones) depends on the phone, the PC, the cable or network and other running software.

## Compatibility notes

Windows 11 (x86-64) is the confirmed desktop platform. The practical number of simultaneous devices and wireless performance depend on the computer, device capabilities, USB connections, network conditions and firewall settings. The program sets no fixed device limit.

Compatibility has not yet been established for:

- Windows 10 and Windows on ARM
- Android 10 devices, including audio
- Tablets, foldables, Android TV and car displays
- Installation and updates from standard (non-administrator) Windows accounts
- Removable SD cards, phone USB storage and mapped network drives
- More than four simultaneous devices
- Restricted networks and firewalls, and wireless transfer performance across devices
- A broad range of graphics hardware, screen readers and Windows high-contrast mode
- Update notices against a live release, including after the PC wakes from sleep
- Store-managed updates to a later version (no later version has been published yet)
