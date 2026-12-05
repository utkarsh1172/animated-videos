import sys


def local_only(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
        addr = args[0] if event == "socket.getaddrinfo" else args[-1][0]
        if addr not in ("localhost", "127.0.0.1", "::1", None):
            raise PermissionError(f"Offline studio blocked {addr}")


sys.addaudithook(local_only)
