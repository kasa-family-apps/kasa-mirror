<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Contributing to KASA Mirror

Thank you for contributing to KASA Mirror (GPL-3.0-or-later). Focused contributions with a clear purpose are welcome.

## Before you start

- Look at the open issues; for anything larger than a fix, open an issue first so we can agree on the approach.
- Read `BUILDING.md` (setup), `docs/ARCHITECTURE.md` (Mutantopus modular architecture) and `AGENTS.md` (rules that also apply to people).

## Rules that keep the project healthy

1. **Architecture.** One small brain wires independent arms. Arms never import each other; they share only `kasamirror/ports.py`. Keep files focused on one job, and do not split a file only to make more files. `python tools/nophone.py architecture_check` must pass.
2. **Texts and languages.** All user-visible text is a key in `kasamirror/arms/language/locales/*.json` (15 languages). New or changed text comes with all 15 translations, or the pull request says which are still missing (English is the fallback). Do not write text literals into widgets. Names, technical protocol words, numbers and brand names are not translated.
3. **Small and light.** Do not add a dependency, background work or startup cost without a clear reason. A change that touches picture quality, speed, memory or package size should say what was measured before and after in the same conditions.
4. **Privacy and safety.** No telemetry, accounts, silent downloads, or workarounds for Android's security prompts or protected-content limits. Never commit keys, tokens, personal paths or private e-mail addresses, device serial numbers, private screenshots or recordings. Use sample data; product media must be approved and free of personal information. Agent-related changes must describe the actual same-user access boundary, third-party data handling and any unverified client or device behavior; do not claim client registration is a security boundary.
5. **Licence.** Your contribution is under **GPL-3.0-or-later**. Each new source file starts with:
   ```
   SPDX-License-Identifier: GPL-3.0-or-later
   Copyright (C) <year> <your name or "KASA Mirror contributors">
   ```
   (in the file's comment style). By opening a pull request you confirm that you wrote the change or have the right to submit it under that licence.
6. **Tests.** Run the checks for the area you changed (`BUILDING.md`, "Checks") and say in the pull request what you ran and what you could not run (for example, tests that need a real phone).

## Pull requests

- One topic per pull request, a short description of what and why, and the checks you ran.
- Keep the diff free of unrelated formatting or renames.
- Translation fixes are welcome: change the one JSON key and say which language.

## Bugs

Use the issue form. Include the Windows version, the KASA Mirror version (About), the phone model and Android version, and what you expected. **Do not attach screenshots or recordings that show private content.**
