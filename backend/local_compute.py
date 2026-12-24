"""Coordinate resource-heavy local inference and rendering in this studio process."""

import threading

LOCAL_COMPUTE_LOCK = threading.Lock()
