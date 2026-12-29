"""Private stdin/stdout worker started by the desktop host."""

import os
import sys
from pathlib import Path

from busconfig.desktop.application import Workstation
from busconfig.desktop.boundary import Grants
from busconfig.desktop.protocol import Session


def main():
    grants = Grants()
    home = os.environ.get("BUSCONFIG_WORKSTATION_HOME")
    app = Workstation(Path(home), grants) if home else None
    Session(app, grants=grants).serve(sys.stdin.buffer, sys.stdout.buffer)


if __name__ == "__main__":
    main()
