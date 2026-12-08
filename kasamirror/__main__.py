# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
from __future__ import annotations

import sys

def main():
    if "--agent" in sys.argv or "--agent-mcp" in sys.argv:          # the console client and the MCP server of the agent door: no window, no brain, never an error window
        try:
            if "--agent" in sys.argv:
                from .agent_client import cli
                sys.exit(cli(sys.argv))
            from .agent_mcp import serve
            from .brain import agent_commands
            sys.exit(serve(agent_commands()))
        except SystemExit:
            raise
        except BaseException:                                          # noqa: BLE001  (a program without a console has nowhere to show a traceback: the exit code tells)
            sys.exit(3)
    if "--agent-help" in sys.argv:                     # what an agent should know, printed
        from .agent_client import streams
        from .brain import agent_help
        out = streams()[1]
        out.write(agent_help())
        out.flush()
        sys.exit(0)
    if "--command-add" in sys.argv:                    # Setup's step: the `kasamirror` command (no window, no brain)
        from .brain import command_path
        command_path(True)
        sys.exit(0)
    if "--uninstall-cleanup" in sys.argv:              # the uninstaller's step: the command and what was added to agent programs go
        from .brain import command_path, disconnect_agents
        disconnect_agents()
        command_path(False)
        sys.exit(0)
    from .brain import Brain, run_adb_setup
    if "--adb-setup" in sys.argv:                      # Setup's own step: no window, no brain
        sys.exit(run_adb_setup(sys.argv))
    sys.exit(Brain(sys.argv, single_instance="--new-instance" not in sys.argv).run())


if __name__ == "__main__":
    main()
