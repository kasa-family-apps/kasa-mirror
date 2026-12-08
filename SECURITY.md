<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

- Use GitHub's **private vulnerability reporting**, if available (Security tab > Report a vulnerability).
- If that is not available, write to **kasafamilyapps@gmail.com** with the subject "KASA Mirror security".

Describe what you found, the version, the steps to reproduce it and what you think the impact is. Use made-up data in any example: **never send real passwords, tokens, screenshots of a real phone, or personal files.** The maintainer will review reports as promptly as possible; a fixed response time is not guaranteed. Please give a reasonable time to fix a problem before you publish details.

## What is in scope

- The Windows application and the phone-side helper in this repository.
- The way the PC and the phone authenticate each other (a random secret per session and a mutual proof; the connection is on the phone's local socket reached through adb).
- The Setup and uninstaller (what they write, what they delete).
- The update notice (it must never download or run anything by itself).
- The local agent interface, same-user and remote-connection boundaries, protected screen handling and temporary inspection picture cleanup.

## What is not in scope

- Android, adb, Qt, FFmpeg or other third-party components themselves: report those to their own projects (we are glad to hear it too).
- The normal access explicitly authorized by the phone owner is not itself a vulnerability. Report unexpected access, authorization bypasses or misuse of an authorized connection.
- Android's own limits on protected content: KASA Mirror does not work around them and will not.

## Supported versions

Only the newest released version receives fixes.

## Principles

KASA Mirror collects no telemetry and has no account system. Mirror sends no screen content, files or device details to the developer. Its own transfers are local. External agents may receive and process information through their own services. The local interface rejects remote connections and is designed for programs under the same Windows account; it does not authenticate individual agents or enforce per-agent permissions. Registration is not an access-control boundary. Report unexpected access or protection bypasses privately; do not include sensitive data.
