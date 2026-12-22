<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# KASA Mirror — Features

KASA Mirror shows the screen of an Android device in a window on a Windows PC and lets you control it with the mouse and keyboard, over a USB cable or over your local Wi-Fi network.

**Free & Open Source · No Accounts · No Ads · No Tracking**

Features and usage guide for **KASA Mirror 1.3.0**. Version 1.3.0 is not released yet: its source is published, and the released version is 1.2.0 until 1.3.0 appears in the Microsoft Store. See [compatibility notes](#compatibility-notes) for device and platform limits.

## Contents

- [Requirements](#requirements)
- [Connecting a device](#connecting-a-device)
- [Picture](#picture)
- [Mouse and keyboard](#mouse-and-keyboard)
- [Phone controls](#phone-controls)
- [AI agents](#ai-agents)
- [Several phones](#several-phones)
- [KASA Control Center](#kasa-control-center)
- [Windows and view](#windows-and-view)
- [Phone sound](#phone-sound)
- [Screenshots](#screenshots)
- [Screen recording](#screen-recording)
- [File transfer](#file-transfer)
- [Installing an app (APK)](#installing-an-app-apk)
- [Menus, toolbar and shortcuts](#menus-toolbar-and-shortcuts)
- [Settings](#settings)
- [Themes and languages](#themes-and-languages)
- [Installing, updating and uninstalling](#installing-updating-and-uninstalling)
- [Privacy and connection protection](#privacy-and-connection-protection)
- [Price and licence](#price-and-licence)
- [New in 1.3.0](#new-in-130)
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
- **Mirror all**, **Multi view** and **Mirror all in separate windows** appear when two or more devices are ready.
- **Drag to mirror:** drag a ready device's card out of the main window and its mirroring starts in a separate window where you drop it. Dropping it inside the window or cancelling starts nothing.
- A phone connected by USB and Wi-Fi at the same time is shown as one card, and USB is preferred. An open connection is kept.
- **×** removes a card from the list for the current session and closes its view. Nothing is forgotten; the card returns when the device really reconnects.
- **Refresh** reads the devices again, asks adb to reconnect offline connections and clears dead or duplicate entries. It also brings back a card you removed if that device is still reachable. It does not restart active mirroring, sound or recording.
- A Wi-Fi connection that is already offline when the program starts is not listed; a phone that drops while the program is running stays listed as offline and becomes ready again when it returns.
- If a mirrored phone disappears for a few seconds, only its own view is closed; the others continue.

![KASA Control Center beside three mirrored phones](images/01-control-center-three-phones.png)

*Galaxy S22 Ultra is a real phone. Pixel 9 Pro, Xiaomi 15, OnePlus 13 and Galaxy S25 are simulated demo devices; the pictures do not show tests on those models.*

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

More animations: [USB and wireless](ANIMATIONS.md#usb-and-wireless)

## Picture

- Up to the phone's native resolution; the picture follows the phone when it rotates.
- H.264 video. The program requests up to 60 frames per second at about 16 Mbit/s; the rate actually reached depends on the phone, the PC and the connection. If a phone's encoder refuses a size, a smaller one is tried.
- Video is decoded by the graphics hardware (Direct3D 11) when it passes the program's own check, otherwise by the processor.
- Drawn by the graphics card (OpenGL 3.3) with Lanczos scaling, with a processor path as fallback.
- **Picture quality:** general quality or a per-phone override: Automatic, Full, High (longest side 1920), Medium (1280), Low (960). A phone can follow the general setting again. General changes apply to connected phones that follow it; the picture size changes within the running connection, without interrupting mirroring. Automatic adapts to the displayed picture and available performance.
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
- **Keep the phone's screen on** (a setting you switch on; all connected phones, mirrored or not, over USB or Wi-Fi; not offered for TV, car and watch devices): regularly tells the phone that it is in use. The phone's screen timeout and developer settings are not changed. When the connection ends or KASA Mirror closes, the phone follows its own screen timeout again. It does not wake or unlock a sleeping phone, you can still turn the screen off by hand, and you are told if a phone refuses.
- **Dark phone screen** (Device menu or Control Center): on supported phones, switches the phone's own screen dark while mirroring goes on. You can turn it back on at any time. When mirroring ends normally, KASA Mirror asks the phone to do this as well; if the screen stays dark, use the phone's power button. You are told if a phone does not support this. It is separate from the screen on/off button, which works like the power button.

More animations: [Dark phone screen](ANIMATIONS.md#dark-phone-screen)

## AI agents

- Use the Devices page or Settings to detect supported agent programs already on the PC and add or remove Mirror's local tool registration. No account link, provider login, API key or agent installation is required by Mirror. Agents can inspect and control phones and Mirror windows, list and open available apps, and use normal file and capture functions without taking over physical desktop input. Active windows have a glowing border.
- Protected screens are not returned by the screen tree; password field text is omitted from tree results. This does not hide all visible or clipboard information.
- The local interface accepts programs under the same Windows account; client registration is not a permission system. An external agent may process the information it receives through its own service. See [AGENTS.md](AGENTS.md) for verified clients and data handling.

## Several phones

- Each phone has its own tab and independent connection. The program sets no fixed limit on the number; the practical limit depends on the PC, the USB ports and the network.
- **Separate window**: from the tab menu, or by dragging a tab or a multi view header out of the main window. Drag the window back onto the main window to rejoin. The connection, sound and a running recording continue. While you drag, a small live picture of the phone follows the pointer.
- **Multi view**: all phones in one grid (two side by side; three or four in a 2×2 grid; five or six in 3×2, and so on). Drag the headers to reorder (the order is remembered), focus one phone, reset the layout. The selected phone receives the shortcuts and is the one you hear. Zoom steps apply to all phones shown.

![Five phones side by side, each in its own window](images/03-five-phones-normal-windows.png)

*One real phone and four simulated demo devices.*

More animations: [Control several phones](ANIMATIONS.md#control-several-phones)

## KASA Control Center

- A permanent tab with a card for each mirrored phone. Choose **Selected device** or **All devices**; the current target is always shown. A phone's mirroring can be ended from its card.
- **Capture:** screenshot, region (one phone only) and recording.
- **Power and rotation:** screen on/off and rotate left or right.
- **This phone:** phone screen on or dark, phone sound and volume, picture quality, and normal or frameless window. An action that is not possible for all devices at once is not available for that choice.
- **Captures:** opens the screenshot or video folder. After saving, **Show in folder** selects the file in File Explorer.
- Magnetic snapping and effects, device refresh, wireless connection, file transfer and all settings are reachable from here. The controls use the same values as the menus and Settings.
- When every phone has a window of its own, the tab comes to the front by itself; **Show KASA Control Center automatically** in Settings turns this off.

<p align="center"><img src="images/05-control-center-all-devices.png" width="420" alt="KASA Control Center with all devices selected" /></p>

![Choosing one phone or all of them in the Control Center](docs/media/animations/kasa-mirror-multi-phone-control.webp)

*One real phone and simulated demo devices.*

## Windows and view

- Zoom from 25 % to 200 % in steps of 25 %. **100 % aims to match the phone's physical screen size on your monitor**, using the display dimensions reported by Windows and the phone or entered by hand. If a reported size is wrong or missing, type the diagonals in inches to calibrate. With the ratio locked, the phone picture fits the remembered window; screen size and window limits can still leave space.
- **Fit to screen** and **full screen** (F11; leave with Esc, F11 or the on-screen button).
- **Lock window ratio** keeps the phone's shape while resizing (on by default).
- A picture larger than the window is moved with **Space + drag** or **Space + wheel** (Shift for sideways). A small on-screen helper explains this and can be switched off.
- **Magnetic windows**: separate phone windows snap to each other, to monitor edges and to the visible edges of other programs' windows; each of the three can be switched separately. Other programs' windows are never moved, resized or grouped. Linked phone windows move and resize together, come to the front together, keep their arrangement when a phone rotates and, with the ratio locked, close the gaps between them. Hold **Shift** while dragging to separate them or to pass an edge without snapping.
- **Magnetic window effects**: three visual effects (Blue Arc, Plasma Curtain, Spark Bridge) and three sounds (Magnetic Pulse, Electric Arc, Plasma Fusion), with adjustable intensity and volume. Both can be turned off.
- **Frameless view** (Alt+B): a phone in a separate window with only its picture and a thin edge. Drag the edge to move the window, its outer rim and corners to resize; a right click on the edge or Alt+B brings the normal frame back. While recording, the edge is red. A window opens with its normal frame the next time.
- Window positions and sizes are remembered, and windows are brought back into view when monitors change.
- Closing the main window ends the program, including its other windows; if a file copy is running, you are asked first.
- One instance of the program runs per user; starting it again brings the window to the front.

![Five frameless phone windows joined into one row](images/04-five-phones-frameless-joined.png)

![Switching all phone windows to frameless and back](docs/media/animations/kasa-mirror-frameless-windows.webp)

*One real phone and simulated demo devices.*

More animations: [Join and separate windows](ANIMATIONS.md#join-and-separate-windows) · [Blue Arc effect](ANIMATIONS.md#blue-arc-effect) · [Plasma Curtain effect](ANIMATIONS.md#plasma-curtain-effect) · [Spark Bridge effect](ANIMATIONS.md#spark-bridge-effect) · [Snap to a monitor edge](ANIMATIONS.md#snap-to-a-monitor-edge) · [Snap to another program](ANIMATIONS.md#snap-to-another-program) · [Rotate the phone](ANIMATIONS.md#rotate-the-phone)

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
- **Group screenshot:** all mirrored phones side by side in one picture, in their own proportions, without the desktop or other programs (Capture menu, or **All devices** in the Control Center).
- A notice says what actually succeeded; click it to show the file in File Explorer.

![One picture of all mirrored phones](docs/media/animations/kasa-mirror-screenshot-all.webp)

*One real phone and simulated demo devices.*

More animations: [Take a screenshot](ANIMATIONS.md#take-a-screenshot)

## Screen recording

- Records a phone's screen to an **MP4** file (H.264 video; AAC audio when the phone provides its sound). The phone's encoded streams are written without re-encoding. If no sound arrives, the recording continues without sound.
- Recording sound does not depend on whether you are listening live.
- The same device and app compatibility limits as for [phone sound](#phone-sound) apply to audio in recordings.
- If the picture size changes (for example on rotation), recording continues in a new file.
- The file is completed when you stop, disconnect or close the program; it is written in parts of about one second, so that an interrupted file is designed to play up to the last completed part.
- A red recording indicator shows the time. A notice on completion opens the file's location. Default folder: `Videos`; changeable.
- **Group recording:** all mirrored phones side by side in one MP4 file. A group recording has **no sound**. If one phone disconnects, the others continue; the recording ends with the last phone.

More animations: [Record a phone](ANIMATIONS.md#record-a-phone) · [Group recording](ANIMATIONS.md#group-recording)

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

![File transfer between the computer and a phone](images/06-file-transfer.png)

*The phone shown is a simulated demo device.*

More animations: [Copy a file](ANIMATIONS.md#copy-a-file)

## Installing an app (APK)

- Drop one APK file onto a phone's picture. A window shows the app, package, version, size and phone; nothing is installed until you choose **Install**.
- You can choose **Copy as a file instead**, or cancel. After installing, **Open app** starts it.
- An app that is already installed is updated and keeps its data. A newer version is not replaced by an older one, and an app from another source (another signature) is not changed.
- Android's own checks stay in place: the phone may ask for confirmation on its screen or refuse the installation, and you are told why. Install only files from sources you trust.

![Dropping an APK file onto a phone's picture and confirming](docs/media/animations/kasa-mirror-apk-drag-install.webp)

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
| Alt+B | Frameless view (separate phone window) |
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

<p align="center"><img src="docs/media/animations/kasa-mirror-themes-four.webp" width="560" alt="The device list in four themes" /></p>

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

## New in 1.3.0

- **New:** [KASA Control Center](#kasa-control-center); drag a device card to mirror it, and all ready phones in [separate windows](#device-list) with one command; snapping to other programs' windows, automatic alignment and [effects](#windows-and-view); [frameless view](#windows-and-view); [dark phone screen](#phone-controls) on supported phones; [APK install](#installing-an-app-apk) by drag and drop; [group screenshot](#screenshots) and silent [group recording](#screen-recording).
- **Improved:** the phone's screen can be kept on, when you switch this on, without changing phone settings; picture quality changes without interrupting mirroring; lossless screenshots are saved faster (the time depends on the phone, the picture and the PC); simpler device management, help balloons that match the theme and easier access to saved files.

## New in 1.1.0

These changes are part of version 1.1.0, in the Microsoft Store edition and the standalone installer; the source is the tag `v1.1.0`. Changes of later versions are described in the sections above.

- **Text size:** Settings > General offers 100, 105, 110, 115 or 120 % on top of Windows' own text size setting. It is applied at once, saved, and does not touch the phone picture. The program also follows a change of Windows' text size (and of screen resolution and scaling) while it runs.
- **File transfer right-click menu:** Open, Open with, Cut, Copy, Paste, Rename, Delete, New folder and Properties, for the PC and for phones. A phone's file is opened from a read-only temporary copy on the PC. **Cut** removes an original only after every file of it was written and verified in the destination (a cancelled, failed or partly skipped copy keeps the original). **Delete** always asks first: on the PC it goes to the Recycle Bin, on a phone it cannot be undone. Nothing is replaced silently. Copying itself still never deletes anything.
- **Magnetic windows:** the main window can join the group of phone windows. With **Lock window ratio** on, a joined group is resized as one piece, in proportion; with the lock off, resizing follows Windows' own behaviour: the dragged edge or corner moves, the opposite one stays, and windows joined to the moving edge are carried along (the animations on the animations page show the 1.0.0 behaviour). The coloured join line follows Windows' window stacking, so windows above the group cover it.
- **Lock window ratio** is also in the View menu, and stays in Settings; both show the same setting.

## Limitations

- 64-bit Windows (x86-64) and Android devices only; iPhone and iPad are not supported.
- Android 9 and older and watches are not supported. Wireless needs Android 11 or newer.
- One pointer only: no pinch or other multi-finger gestures.
- Apps are installed only from an APK file you drop and confirm (one file at a time; no split packages). No phone camera or microphone streaming, no game controller support.
- The dark phone screen works only on phones that support it. If the phone itself is asleep or locked, wake it first.
- Region screenshots are for one phone at a time; group recordings have no sound.
- No selection of a secondary or virtual display.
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
- Dragging and snapping across monitors with different scaling, and high-DPI displays
- APK installation and the dark phone screen across manufacturers and Android versions
