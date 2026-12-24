"""Supervise one local render command, stopping it if the studio disappears."""

import os
import select
import signal
import subprocess
import sys


def stop_child(child):
    if child.poll() is not None:
        return
    try:
        os.killpg(child.pid, signal.SIGCONT)
        os.killpg(child.pid, signal.SIGTERM)
        child.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    except ProcessLookupError:
        pass


def main():
    if len(sys.argv) < 2:
        return 2
    child = subprocess.Popen(sys.argv[1:], stdin=subprocess.DEVNULL, start_new_session=True)
    stopped = False

    def stop(_signum, _frame):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    pending = b""
    while child.poll() is None and not stopped:
        ready, _, _ = select.select([sys.stdin.fileno()], [], [], 0.25)
        if not ready:
            continue
        data = os.read(sys.stdin.fileno(), 1024)
        if not data:
            stopped = True
            break
        pending += data
        while b"\n" in pending:
            line, pending = pending.split(b"\n", 1)
            try:
                if line == b"pause":
                    os.killpg(child.pid, signal.SIGSTOP)
                elif line == b"resume":
                    os.killpg(child.pid, signal.SIGCONT)
                elif line == b"cancel":
                    stopped = True
            except ProcessLookupError:
                pass
    if stopped:
        stop_child(child)
        return 1
    return child.returncode or 0


if __name__ == "__main__":
    raise SystemExit(main())
