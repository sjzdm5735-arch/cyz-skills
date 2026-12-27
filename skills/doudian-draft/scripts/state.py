"""Revisioned local JSON for settings and the per-shop draft journal."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json
import os
import tempfile

from edition import APP

HOME = Path.home() / ".config" / APP


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), default=str).encode()).hexdigest()


def read_version(file):
    if not file.exists():
        return None, "new"
    raw = file.read_bytes()
    return raw.decode("utf-8-sig"), sha256(raw).hexdigest()


@contextmanager
def lock(file):
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o777 if os.name == "nt" else 0o700)
    if file.is_symlink() or file.parent.is_symlink():
        raise ValueError("不能写入链接文件")
    with file.with_suffix(".lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("另一窗口正在更新，请重新读取") from exc
        yield  # closing releases the OS lock even on interruption


def commit(file, data, expected):
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    with lock(file):
        if read_version(file)[1] != expected:
            raise ValueError("文件版本已改变。重新读取并合并本次修改，勿覆盖其他窗口")
        fd, tmp = tempfile.mkstemp(dir=file.parent, prefix=".next-")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, file)
        finally:
            Path(tmp).unlink(missing_ok=True)
    return sha256(payload).hexdigest()
