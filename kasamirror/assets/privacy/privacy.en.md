# KASA Mirror — Privacy Policy

Version 3.4 | KASA Mirror 1.3.0 | Effective upon publication of KASA Mirror 1.3.0

## 1. Our approach to privacy

KASA Mirror is a free, open-source application that lets you view and control your Android device on your Windows computer.

KASA Mirror does not collect any user data on behalf of the developer. Your screen, audio, files, typed text, device information and usage habits are not sent to the developer. No account is required. The application contains no advertising, tracking, usage analytics or telemetry. The developer operates no server or cloud service for KASA Mirror.

The application processes your information on your own devices to provide the features you choose to use. When an external AI agent is used, information returned to it may also be processed outside your devices, as described below.

## 2. How the application processes your information

Screen, audio and control. Your screen and, when enabled, audio are transmitted to your computer over USB or your local network. They are not saved as recordings unless you request a capture or recording. Temporary agent inspection pictures are handled separately below. Mouse and keyboard input and typed text are sent to the phone; the application does not record what you type. Private content and notifications may appear on the mirrored screen. Screens protected by Android may not be visible; KASA Mirror does not bypass these protections. During mirroring, you can turn off the phone’s physical display while its mirrored screen remains visible on your computer. This does not bypass Android’s screen protection or change the screen timeout setting. Connect only devices you are authorized to use.

Clipboard. When you paste text from your computer to your phone, the phone's existing clipboard contents may be replaced and the new text may remain there. When you request text from the phone, it can replace the computer's clipboard. The app does not continuously monitor or synchronize the two clipboards. Agent inspection and capture commands do not change the computer's clipboard unless explicitly requested through the relevant tool.

Device information. Device names, models, serial numbers, Android versions, device types and screen dimensions are used locally to list devices and manage connections.

Wireless connection. On Android 11 and later, wireless connections use Android's encrypted wireless debugging feature. Pairing codes are not saved. The application may search your local network for devices previously paired with this computer and reconnect to them. Google's Android connection tool (ADB) is not used for unencrypted wireless connections.

File transfer. Files are transferred directly between your phone and computer, or between two phones through your computer. File integrity is checked. Manual file deletion and replacement ask for confirmation; cutting moves files only after successful verified transfer. A local program using the agent interface can also operate these file controls, including confirmation dialogs, without a separate personal approval. Files and file information are not sent to the developer.

Screenshots and recordings. Manual screenshots and selected screen regions are copied to your computer's clipboard and saved as PNG files in your chosen folder. Requested agent captures are saved there without changing the computer's clipboard unless requested. Individual capture and recording filenames include the device name and time. When you capture or record all mirrored devices together, their screens are combined into a single PNG or MP4 file; the group filename does not include individual device names. Video recordings you start are saved as MP4 files in your chosen folder. Individual recordings can include audio on supported devices; combined recordings have no audio.

APK installation. When you request installation of an Android application package (APK) from your computer, KASA Mirror asks for confirmation and sends the package to the selected phone for installation through ADB. It may read the installed application’s version and launch the application if you request it. Installation may update an existing application; Mirror does not use this feature to downgrade or uninstall applications. The package is not sent to the developer.

Phone settings. The rotation feature may change the corresponding phone settings. The application remembers the earlier values and restores them when a connection permits. If the connection is lost or the application stops unexpectedly, rotation changes may remain until the next connection. Changes not permitted by Android are not made, and settings you subsequently change yourself are preserved.

Keep screen on. When enabled, this feature sends periodic activity signals to your connected phone, over USB or your local network, even when mirroring is not active. It reads the phone’s effective screen timeout to determine how often to send these signals. It does not change the screen timeout or the developer setting to keep the screen on while charging, and it does not unlock or wake a sleeping phone. When the signals stop, the phone follows its own screen timeout and power settings. When upgrading from an earlier Mirror version, the application may restore the original screen timeout recorded by that version, but only if the current value still matches the value previously set by Mirror. A timeout you subsequently changed yourself is not overwritten. If the phone is unavailable, the restoration record is kept locally until the phone can be reached.

AI agents. The connection manager detects supported agent programs already installed or configured on your computer. When you choose Connect, it adds a local tool registration to the selected program's settings. KASA Mirror does not link accounts, ask for a provider login or API key, install agent programs or connect directly to AI providers. KASA Mirror provides a local interface through which other programs can inspect and operate its windows and connected phones. They may request pictures, visible controls and text, clipboard text, available phone apps, device information, file listings and file operations, and perform input and normal Mirror functions. The screen control list is requested only when needed. The application checks Android's screen protection, does not return the list for protected screens, and omits text of password fields from that list. Other visible content and clipboard text may still contain sensitive information, including clipboard text marked sensitive by Android. The local interface is designed for programs running under the same Windows account and rejects remote connections. Any local program under that account can use the interface, start KASA Mirror and operate its normal functions without separate confirmation from you. It does not authenticate individual agents or enforce per-agent permissions, and there is no switch to disable this access. The connection manager adds or removes Mirror's registration in supported clients; it does not grant or revoke access to the underlying interface. Use only trusted software.

Agent inspection pictures. Images returned through the persistent MCP connection are sent from memory; Mirror does not write those inspection images to a file. Single-command console use creates temporary image files in its own local folder, normally removed within five minutes while Mirror is running or when the agent finishes. Leftover inspection files are cleaned on startup and normal shutdown; the standalone uninstaller also cleans them. Deletion failures are retried. Cleanup of this separate inspection folder on Store removal has not been verified. Explicitly requested saved screenshots and recordings are not part of this automatic cleanup. An agent may retain its own copies independently of Mirror.

## 3. Local data and preferences

Language, theme, window and display preferences, recording and transfer folders, update settings and per-phone preferences are stored in the application data folder on your computer. Paired device names and one-way summaries of serial numbers, rather than the serial numbers themselves, are remembered locally. The application does not create log files or use its own cloud synchronization.

When you choose Connect or Disconnect for an agent, Mirror reads and updates its registration in that program's settings. It may create local help or skill files and keeps a record of registrations it made for later cleanup. Scanning clients only reads installation and configuration state. Other settings are not intentionally changed.

If you accept the download of Google's connection tool, the tool and a record of your licence acceptance are also stored on your computer. Files you save remain in the locations you choose.

## 4. Components left on your devices

For mirroring or when the keep-screen-on feature is enabled, a helper program containing no personal data is copied into a temporary folder on your phone. It runs with your connection authorization. When mirroring is not active, the keep-screen-on feature can use a temporary control-only session that does not transmit video. The helper is stopped when its session ends; a control-only session also stops after 60 seconds without control messages. The helper file is not automatically removed. ADB may continue running on your computer after the application closes. Windows, Android and ADB may retain their own connection authorizations and pairing records. These are outside KASA Mirror's control.

## 5. Internet connections and third parties

Updates. KASA Mirror obtained outside the Microsoft Store connects to GitHub to check for newer releases. Automatic checks run once a day by default; you can change their frequency and time, turn them off or check manually whenever you choose. No account information, device identifier or user content is sent to GitHub; GitHub can see the connection's IP address and time. KASA's own update system does not automatically download or install updates. If a newer release exists, the update button opens the official release page. Updates for the Microsoft Store version are managed by the Store according to its own settings; that version does not query GitHub for updates.

Google's connection tool. If a compatible, trusted ADB is already on your computer, it is not downloaded again. Otherwise, you can download it during setup or later by accepting Google's Android SDK License Agreement. KASA Mirror contacts Google for this purpose only when you start the download. The downloaded tool's integrity and Google LLC digital signature are verified. Google may process connection information such as your IP address.

Local connections and other services. Mirror's own screen, audio and file transfers remain between your devices. External AI agents may process information in their own software or online services, including sending it to their provider and retaining it in history, logs or files. This is separate from Mirror's own Internet connections. Mirror cannot control those services, their privacy policies or their retention. Measures are in place to protect connections; security also depends on the security of your devices and network. Third-party component licences are provided with the installation. Microsoft Store, WinGet, GitHub and other download sites apply their own privacy policies. If this policy is hosted on GitHub Pages, GitHub may process visitor connection information; the policy page contains no advertising or analytics scripts.

If you enable Windows clipboard synchronization, OneDrive or similar services yourself, those services may synchronize clipboard contents or files saved to your chosen folders. KASA Mirror does not initiate or manage that synchronization.

## 6. Your data, your control

Screenshots, recordings and copied files remain in your chosen locations until you delete them. Uninstalling the application does not delete them.

Uninstalling KASA Mirror deletes the application's settings and preferences, its cache and temporary files, the ADB tool it downloaded and the record of your licence acceptance. There is no option to keep them. In the Setup version the uninstaller deletes them, first closing the downloaded ADB copy if it is still running; files in the application data folder that it cannot recognise as the application's own are left in place. The Microsoft Store version keeps its ordinary app data in a separate package data area, which Windows removes when you uninstall the app. Temporary agent inspection files use a separate local folder; automatic cleanup of that folder and external agent registrations on Store removal has not been verified. Removing one version does not delete the other version's data.

The standalone installer and uninstaller close their own windowless agent helper processes. During standalone removal, Mirror attempts to remove agent registrations it created and its own unmodified skill files where applicable. Independently created registrations, modified files and an agent's own history or copies are not automatically erased. You can remove a Mirror registration from the agent's settings; this is not an access restriction for other local programs.

Other ADB installations, ADB's own connection keys and records, records kept by Windows and the helper file on your phone are not removed.

You can revoke connection authorizations on your phone at any time and manage audio, screenshots, recording, folder preferences and update checks yourself. You can avoid using external agents, stop or disconnect them, and revoke the phone's debugging authorization. Client disconnection does not disable the local agent interface; to prevent other local software from using a phone through Mirror, revoke the phone's connection authorization and use a trusted Windows environment.

## 7. Contact

Developer: Emre Doğan

Support: kasafamilyapps@gmail.com

You can email us for support, suggestions and complaints. The information you share is used to assess and respond to your message.

This policy is updated when the application's handling of information changes. The Turkish and English texts explain the same information.
