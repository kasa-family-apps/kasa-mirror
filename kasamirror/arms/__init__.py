# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The arms: independent modules, each with its own control centre (the package's __init__.py) and its own
suckers (the files inside). An arm never imports another arm; it meets the others through kasamirror.ports,
and the brain connects them. tools/architecture_check.py enforces this."""
