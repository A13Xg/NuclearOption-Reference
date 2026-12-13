"""atomicio: write a file so that a crash or a second writer never leaves it half written.

    write_text(path, text)    write_bytes(path, data)

The data goes to a uniquely named temporary file in the same folder, which then replaces the target in one step (os.replace). Two runs
writing the same file at once each use their own temporary file, so neither truncates the other; the last one wins whole. On Windows
os.replace fails with PermissionError while another program (an editor, a virus scanner) holds the target open, so it is retried a few times
before the error is raised; the temporary file is removed either way.
"""
import os
import tempfile
import time

RETRIES = (0.05, 0.2, 0.5)   # seconds to wait before each retry of a replace refused with PermissionError


def write_bytes(path, data):
    path = os.path.abspath(path)
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        for wait in RETRIES + (None,):
            try:
                os.replace(tmp, path)
                return path
            except PermissionError:
                if wait is None:
                    raise
                time.sleep(wait)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def write_text(path, text):
    """Write text as UTF-8 with \\n line endings."""
    return write_bytes(path, text.encode("utf-8"))
