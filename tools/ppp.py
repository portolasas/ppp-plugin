"""Command line of ppp. Call: python -I <plugin>/tools/ppp.py <command> [options]

Runs with the Python standard library only (3.10 or later). `-I` keeps the script directory off sys.path,
so the package next to this file is added explicitly.

An old copy hands the command to the newest installed copy (agent.forward, decision of the user 14.12.2026); the copy
started that way renews ~/.ppp/tool-call.txt and the starter, so the next call without a hook goes to it directly.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ppplib import agent  # noqa: E402
from ppplib.cli import main  # noqa: E402

if __name__ == "__main__":
    if os.environ.get(agent.FORWARDED):   # an old copy started this one: the call without a hook comes here from now on
        agent.write_tool_call()
    else:
        code = agent.forward(sys.argv[1:])
        if code is not None:
            sys.exit(code)
    sys.exit(main())
