"""
Helpers executed in child processes.

This module must only import from the standard library - with the ``forkserver`` (or
``spawn``) multiprocessing start method, the child process imports the module of the
target function, and importing Django models there fails with ``AppRegistryNotReady``.
"""

import fcntl
import os
from pathlib import Path


def create_lock_file(lock_file_path: Path) -> None:
    """
    Create a lock file without releasing.
    """
    fd = os.open(lock_file_path, os.O_RDWR | os.O_TRUNC)
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
