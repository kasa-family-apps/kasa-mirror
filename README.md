# KASA Mirror

![KASA Mirror on Windows with an Android phone](images/KASA-Mirror-reference-updated-preview.png)

*Development preview: the appearance and features shown may differ from Microsoft Store version 1.0.0.*

KASA Mirror is a free program (GPL-3.0-or-later) that shows and controls Android devices on a Windows computer over USB or an encrypted local wireless connection. This repository holds its source code.

## Screenshots

[View the screenshot gallery](GALLERY.md)

## Download

**KASA Mirror 1.0.0 is available in the [Microsoft Store](https://apps.microsoft.com/detail/9NQK6K1V4JB3)** (64-bit Windows 11). It is free and needs no account. The Store signs its own package after certification.

There is no other official download yet. A standalone Setup will be published here only after it is signed (see [Code signing policy](#code-signing-policy)); an unsigned installer is never published.

## Source code

- The complete corresponding source of the released version 1.0.0 is the tag [`v1.0.0`](https://github.com/kasa-family-apps/kasa-mirror/tree/v1.0.0). The `main` branch contains the same source plus later repository files (this README and the build workflow).
- Licence: [LICENSE](LICENSE) (GNU General Public License, version 3 or later).
- Third-party components and their licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the folder [licenses](licenses).
- Building the program from source with free tools, the manual build workflow, and replacing the Qt and FFmpeg libraries: [BUILDING.md](BUILDING.md).
- The KASA name and logos are not covered by the code licence: [TRADEMARKS.md](TRADEMARKS.md).

## Code signing policy

Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org) — for signed Windows installers, once the project is accepted by the SignPath Foundation. Until then the only official Windows release is the Microsoft Store edition and no unsigned installer is published.

- **What will be signed:** the installer `KASA-Mirror-Setup.exe`, built by the GitHub Actions workflow [`build-setup.yml`](.github/workflows/build-setup.yml) from the tagged source in this repository. Every signing request needs manual approval. Third-party libraries (Qt/PySide6, Python, FFmpeg, OpenSSL and the Microsoft runtime) are included as published by their upstream projects and are not signed by this project.
- **Team roles:** KASA Mirror has one maintainer, Emre Doğan (KASA Family Apps), who is author, reviewer and approver. There are no other committers.
- **Security:** multi-factor authentication is used for GitHub and will be used for SignPath.
- **Privacy policy:** [KASA Mirror privacy policy](https://kasa-family-apps.github.io/kasa-mirror/privacy/). The program has no account, advertising or telemetry. The standalone edition's update check only asks GitHub for the latest release number and can be switched off in the settings.

## Contact

KASA Family Apps - Developer: Emre Doğan - kasafamilyapps@gmail.com
