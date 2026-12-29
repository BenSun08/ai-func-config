"""Private stdin/stdout worker started by the desktop host."""

import sys

from busconfig.desktop.protocol import Session


def main():
    Session().serve(sys.stdin.buffer, sys.stdout.buffer)


if __name__ == "__main__":
    main()
