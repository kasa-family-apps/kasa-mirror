<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# KASA Mirror — Frequently asked questions

**Free & Open Source · No Accounts · No Ads · No Tracking**

Answers for KASA Mirror 1.3.0. Version 1.3.0 is not released yet: its source is published, and the released version is 1.2.0 until 1.3.0 appears in the Microsoft Store. For detailed capabilities and compatibility, see [FEATURES.md](FEATURES.md).

## Getting started

### Where can I download it?
KASA Mirror is available in the [Microsoft Store](https://apps.microsoft.com/detail/9NQK6K1V4JB3), which is the main download and update channel. A standalone installer (`KASA-Mirror-Setup.exe`) is also available on GitHub Releases with the same version and features; it is unsigned, so Windows may require confirmation, and the release notes list its SHA-256 checksum. See the [Download section](README.md#download).

### How do I see my Android phone screen on my PC?
Switch on **USB debugging** in the phone's Developer options, connect the USB cable, start KASA Mirror, accept the prompt on the phone and press **Mirror**.

### How do I turn on Developer options?
On most phones: Settings > About phone, then tap **Build number** seven times. Developer options then appears in Settings. Menu names differ between manufacturers.

### Do I need to install an app on the phone?
No. A small helper file is copied to the phone's temporary folder and runs only while you mirror. The file stays in that folder afterwards.

### Which Android devices and PCs are supported?
64-bit Windows (x86-64) and Android devices. USB needs Android 10 or newer (compatibility with Android 10 is not yet confirmed); local Wi-Fi needs Android 11 or newer. Windows 11 is the confirmed desktop platform. See [compatibility notes](FEATURES.md#compatibility-notes) for other Windows configurations and device types.

### Does it work with iPhone or iPad?
No. KASA Mirror is designed for Android devices.

### Do I need administrator rights?
Setup is designed to install for your own Windows account without administrator elevation. Standard-account compatibility is not established.

### Is the Setup signed?
The standalone Setup on GitHub Releases is not digitally signed, and the release page says so. Download it only from the official Releases page and compare its SHA-256 checksum with the one in the release notes. The Microsoft Store package is signed by the Store.

### What is adb, and why does KASA Mirror ask to download it?
adb is Google's tool that lets a computer talk to an Android device. KASA Mirror uses a compatible copy that is already on your PC; otherwise it offers to download Google's Platform-Tools after you accept Google's licence.

## Connecting

### My phone does not appear.
Check that USB debugging is on, try another cable or port (some cables only charge), unlock the phone and press **Refresh** on the Devices tab.

### The card says "Approve USB debugging on the device".
Unlock the phone and accept the **Allow USB debugging** prompt.

### Can I mirror my phone without a cable?
Yes, with Android 11 or newer on the same local network. Turn on **Wireless debugging** on the phone, choose **Connect wirelessly** and pair with a QR code or a six-digit pairing code.

### Wireless pairing does not work.
Make sure both devices are on the same Wi-Fi network and the pairing screen is still open on the phone. Some firewalls, guest networks and routers block local connections. You can also type the address and code shown on the phone.

### Can I connect over the Internet from far away?
No. Connections are by USB or within your local network.

## Using it

### Can I type with my PC keyboard?
Yes. Ctrl+V pastes the PC clipboard into the phone. Long text and special characters go through the phone's clipboard, which replaces its previous content.

### Can I copy text from the phone to the PC clipboard?
Yes. Use the phone clipboard command in the Device menu or Ctrl+C / Ctrl+X in the mirrored picture when the phone app supports it. Ctrl+V sends PC clipboard text to the phone. There is no background clipboard synchronization.

### Can an AI agent use KASA Mirror?
Yes. Use Manage connections on the Devices page or the AI agents settings. Claude Code, Codex and OpenCode have been exercised with real clients; other listed clients have not completed end-to-end testing. See [AGENTS.md](AGENTS.md).

### Does KASA Mirror link my AI account?
No. It detects supported agent programs already on the PC and adds its own local tool registration when you choose Connect. It does not install agents, request provider credentials or connect to AI providers. The agent's own service and account are separate.

### Is the agent connection manager an access-permission system?
No. It registers Mirror's tools with a client. Programs running under the same Windows account can use the local interface. An external agent may process your information through its own service. Use trusted software; disconnecting a client removes its registration, not the underlying local interface.

### Can I pinch to zoom or use two fingers?
No. Only single-pointer touch is available.

### How do I press Back and Home?
Right click (or Esc) is Back. Middle click is Home. The phone's own navigation buttons can also be clicked.

### Can I rotate the phone's screen?
Yes, left or right with the toolbar buttons. The earlier rotation settings are restored when the connection permits; **View > Rotation > Turn auto-rotate back on** restores them by hand. You can also rotate only the picture on the PC.

### Can I turn the phone's screen off while mirroring?
Yes, on phones that support it. **Dark phone screen** (Device menu or Control Center) darkens the phone's own screen while mirroring goes on. You can turn it back on at any time. When mirroring ends normally, KASA Mirror asks the phone to do this as well; if the screen stays dark, use the phone's power button. If a phone does not support this, the program tells you. The separate screen on/off button works like the phone's power button.

### Can the phone's screen stay on by itself?
Yes, if you switch on **Keep the phone's screen on**. It works for connected phones over USB or Wi-Fi, mirrored or not, and does not change the phone's settings. When the connection ends or KASA Mirror closes, the phone follows its own screen timeout again. It does not wake or unlock a sleeping phone.

### Can I hear the phone on my PC?
Yes. It is on by default and can be switched off per phone. Audio is available on compatible Android 11 and newer devices and apps. Android 10 audio compatibility is not established. Some devices and apps do not allow sound capture. The microphone is never used.

### Why is part of the screen black?
Android or the app may protect that content, for example in some banking or video apps. KASA Mirror does not bypass this.

### Can I record the phone screen with sound?
Yes. **Capture > Start recording** saves an MP4 file, with sound when the phone provides it. The limits described for phone sound also apply.

### Can I capture several phones at once?
Yes. Choose **All devices** in the Control Center: all mirrored phones are saved side by side in one picture or one MP4 video. Group videos have no sound.

### Where are screenshots and recordings saved?
By default in `Pictures\Screenshots` and `Videos`. You can change both in Settings. Click the notice after saving to show the file, or open the folders from the Control Center.

### How do I copy files?
Open **Files > File transfer…** and choose the PC or a phone in each panel, or drag files onto a phone's picture. Copying from one phone to another passes through the PC.

### Can I install an app from my PC?
Yes. Drop an APK file onto the phone's picture, check the details and choose **Install**. The phone may ask for confirmation or refuse. Install only files from sources you trust.

### Does file transfer delete or overwrite anything?
Copying never deletes anything, and a name that already exists is never replaced silently: you are asked, and the default keeps both. (Version 1.1.0 adds a right-click menu with Cut and Delete; both are careful: see [New in 1.1.0](FEATURES.md#new-in-110).)

### Can I join several phone windows together?
Yes. Open phones in separate windows and drag them next to each other: they snap together, move and resize as a group, and a coloured line shows the linked edge. Hold **Shift** while dragging to detach one. In version 1.0.0 the main window was not part of the group; since version 1.1.0 it can join.

*Pixel 9 Pro, Xiaomi 15, OnePlus 13 and Galaxy S25 in the pictures are simulated demo devices; Galaxy S22 Ultra is a real phone.*

They also snap to monitor edges and to other programs' windows, which are never moved. The snapping targets and the visual and sound effects can be switched off separately in Settings or the Control Center.

### What is the KASA Control Center?
A permanent tab for managing mirrored phones, one by one or all together. See [KASA Control Center](FEATURES.md#kasa-control-center).

### Can I hide the window frame around the phone?
Yes, for a phone in a separate window: press **Alt+B** for the frameless view, and again for the normal frame.

### Can I display my phone at its physical size?
At **100 %** zoom the program aims to match the phone's physical screen size, using the sizes reported by Windows and the phone. If the result is off, type the diagonals of your monitor and phone in **Settings > General**.

### How many phones can I mirror at the same time?
There is no fixed limit in the program. The practical number depends on your PC, USB ports and network. See [compatibility notes](FEATURES.md#compatibility-notes).

### The picture stutters or lags. What can I do?
Use the current phone's picture quality menu under **View**, or the corresponding Settings controls. Each phone can use the general setting or a separate Automatic, Full, High, Medium or Low choice. Try a USB cable instead of Wi-Fi and close heavy programs if needed.

### How do I change the language or theme?
**Settings > General**. There are 15 languages and five theme choices.

## Privacy, cost and updates

### Is KASA Mirror free?
Yes. All features are free; there are no ads or paid features. It is open source under GPL-3.0-or-later: **Free & Open Source · No Accounts · No Ads · No Tracking**.

### Is any of my data sent to the developer?
KASA Mirror does not send user data to its developer. An external AI agent can process information under its own policy. There is no KASA account, analytics, telemetry or developer server. See the privacy policy in [English](kasamirror/assets/privacy/privacy.en.md) or [Turkish](kasamirror/assets/privacy/privacy.tr.md).

### When does the program use the Internet?
Only for GitHub update checks in the standalone edition (which you can switch off) and optional adb downloads from Google. Microsoft Store updates are managed separately by the Store.

### Does it update itself?
The Microsoft Store edition uses Store-managed updates. The standalone edition notifies you about new releases and opens the release page; you choose when to install.

### How do I uninstall it?
Windows Settings > Apps. Close visible KASA Mirror windows first. In the standalone edition (since 1.2.0), Setup and removal close their own windowless agent helper processes automatically. Its settings, caches, temporary files, licence acceptance record and the adb it downloaded are deleted with it. Your screenshots, recordings and copied files stay, and other adb installations and adb keys are not touched. The Setup and Microsoft Store editions keep separate data areas; removing one does not remove the other edition's data.

### What does "Free & Open Source · No Accounts · No Ads · No Tracking" mean?
**Free & Open Source:** every feature is free and the complete source code is public under GPL-3.0-or-later. **No Accounts:** there is nothing to sign up for. **No Ads:** no advertising and no paid features. **No Tracking:** no analytics, no telemetry and no developer server.

### Where do I get help?
Write to kasafamilyapps@gmail.com. Please report security problems privately to the same address, and never include keys, passwords or personal data in a message.
