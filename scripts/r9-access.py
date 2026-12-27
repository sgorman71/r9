"""Query a compiled SELinux policy entirely in host memory via Debian libsepol."""
import ctypes as c
import hashlib
import os
from pathlib import Path
import subprocess

LIB = Path("/usr/lib/x86_64-linux-gnu/libsepol.so.2")
PIN = "e7d3980298e4c1375f17b987d98006d6969c1a439d4e3ead74ac3c1276493b9c"


def check(code):
    if code:
        raise ValueError(f"libsepol lookup failed ({code})")


class Access:
    """libsepol's service API uses a single process-global policy database."""

    def __init__(self, policy):
        self.policy = Path(policy).resolve()
        if hashlib.sha256(LIB.read_bytes()).hexdigest() != PIN:
            raise ValueError("expected Debian libsepol2 amd64 3.8.1-1")
        self.lib = c.CDLL(str(LIB))
        libc = c.CDLL(None)
        libc.fopen.restype = c.c_void_p
        fp = c.c_void_p(libc.fopen(bytes(policy), b"rb"))
        if not fp:
            raise OSError(policy)
        try:
            check(self.lib.sepol_set_policydb_from_file(fp))
        finally:
            libc.fclose(fp)

    def sid(self, context):
        raw = context.encode()
        sid = c.c_uint32()
        check(self.lib.sepol_context_to_sid(raw, c.c_size_t(len(raw) + 1), c.byref(sid)))
        return sid

    def genfs_context(self, filesystem, path, kind="file"):
        """Resolve the compiled genfs label, including longest-prefix selection."""
        # Debian exposes this API only in libsepol.a, not libsepol.so. Keep the
        # existing shared-library access checks and use a tiny file-only helper.
        helper = Path(os.environ.get("R9_GENFS_HELPER", self.policy.parent.parent / "tools/r9-genfs"))
        if not helper.is_file():
            raise ValueError("build scripts/r9-genfs.c and set R9_GENFS_HELPER")
        return subprocess.check_output([helper, self.policy, filesystem, path, kind], text=True).strip()

    def allows(self, domain, target, kind, permission, *, source_level="s0"):
        source = self.sid(f"u:r:{domain}:{source_level}")
        role = "r" if kind == "process" else "object_r"
        dest = self.sid(f"u:{role}:{target}:s0")
        cls, bit = c.c_uint16(), c.c_uint32()
        check(self.lib.sepol_string_to_security_class(kind.encode(), c.byref(cls)))
        check(self.lib.sepol_string_to_av_perm(cls, permission.encode(), c.byref(bit)))
        # struct sepol_av_decision in sepol/policydb/flask_types.h
        decision = (c.c_uint32 * 5)()
        check(self.lib.sepol_compute_av(source, dest, cls, bit, decision))
        return bool(decision[0] & bit.value)
