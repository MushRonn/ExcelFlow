"""Secure credential storage for AutoExcel using Windows Credential Manager.

Stores OAuth access tokens, refresh tokens, and related secrets in the
Windows Credential Manager vault so they are never persisted in plaintext
settings files, .env, or source code.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Optional

# CRED_TYPE_GENERIC = 1
CRED_TYPE_GENERIC = 1
# CRED_PERSIST_LOCAL_MACHINE = 0, CRED_PERSIST_USER = 1, CRED_PERSIST_ENTERPRISE = 2
CRED_PERSIST_ENTERPRISE = 2
CRED_FLAG_NONE = 0

CREDENTIAL_SIZE = ctypes.sizeof(ctypes.c_void_p) * 2 + 32


class CREDENTIAL_ATTRIBUTE(ctypes.Structure):
    _fields_ = [
        ("Keyword", wintypes.LPWSTR),
        ("Flags", wintypes.DWORD),
        ("ValueSize", wintypes.DWORD),
        ("Value", wintypes.LPBYTE),
    ]


class CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", wintypes.LPBYTE),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.POINTER(CREDENTIAL_ATTRIBUTE)),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_advapi32.CredReadW.restype = wintypes.BOOLEAN
_advapi32.CredReadW.argtypes = [
    wintypes.LPCWSTR,  # TargetName
    wintypes.DWORD,  # Type
    wintypes.DWORD,  # Flags
    ctypes.POINTER(ctypes.POINTER(CREDENTIAL)),  # Credential
]

_advapi32.CredWriteW.restype = wintypes.BOOLEAN
_advapi32.CredWriteW.argtypes = [
    ctypes.POINTER(CREDENTIAL),  # Credential
    wintypes.DWORD,  # Flags
]

_advapi32.CredDeleteW.restype = wintypes.BOOLEAN
_advapi32.CredDeleteW.argtypes = [
    wintypes.LPCWSTR,  # TargetName
    wintypes.DWORD,  # Type
    wintypes.DWORD,  # Flags
]

_advapi32.CredFree.argtypes = [ctypes.c_void_p]

_kernel32.GetLastError.restype = wintypes.DWORD

# Credential target name prefix for AutoExcel Kilo credentials
_CREDENTIAL_TARGET = "AutoExcel:KiloCode"


class CredentialStoreError(Exception):
    """Raised when credential store operations fail."""
    pass


class CredentialStore:
    """Windows Credential Manager backed secure storage for Kilo OAuth tokens."""

    def __init__(self, target_name: str = _CREDENTIAL_TARGET) -> None:
        self.target_name = target_name

    def _credential_exists(self) -> bool:
        """Check if a credential already exists for the target."""
        cred_ptr = ctypes.POINTER(CREDENTIAL)()
        result = _advapi32.CredReadW(
            self.target_name, CRED_TYPE_GENERIC, 0, ctypes.byref(cred_ptr)
        )
        if result:
            _advapi32.CredFree(cred_ptr)
            return True
        err = _kernel32.GetLastError()
        # ERROR_NOT_FOUND = 1168
        if err == 1168:
            return False
        raise CredentialStoreError(f"CredReadW failed with error {err}")

    def save_credentials(
        self,
        access_token: str,
        refresh_token: Optional[str],
        refresh_token_expires_in: Optional[int],
        expires_in: Optional[int],
        scope: str,
        client_id: Optional[str] = None,
        obtained_at: Optional[float] = None,
    ) -> None:
        """Store OAuth tokens securely in Windows Credential Manager.

        The CredentialBlob stores a null-separated set of fields:
        access_token\0refresh_token\0refresh_token_expires_in\0expires_in\0scope\0client_id\0obtained_at\0
        """
        fields = [
            access_token,
            refresh_token or "",
            str(refresh_token_expires_in or ""),
            str(expires_in or ""),
            scope,
            client_id or "",
            str(obtained_at or ""),
        ]
        blob = "\0".join(fields).encode("utf-16-le")

        cred = CREDENTIAL()
        cred.Flags = CRED_FLAG_NONE
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = self.target_name
        cred.Comment = None
        cred.LastWritten = wintypes.FILETIME()
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = ctypes.cast(blob, wintypes.LPBYTE)
        cred.Persist = CRED_PERSIST_ENTERPRISE
        cred.AttributeCount = 0
        cred.Attributes = None
        cred.TargetAlias = None
        cred.UserName = "kilo_oauth"

        if self._credential_exists():
            result = _advapi32.CredWriteW(ctypes.byref(cred), 0)
        else:
            result = _advapi32.CredWriteW(ctypes.byref(cred), 0)

        if not result:
            err = _kernel32.GetLastError()
            raise CredentialStoreError(f"CredWriteW failed with error {err}")

    def read_credentials(self) -> Optional[dict[str, object]]:
        """Read stored OAuth tokens from Windows Credential Manager.

        Returns None if no credential exists.
        """
        cred_ptr = ctypes.POINTER(CREDENTIAL)()
        result = _advapi32.CredReadW(
            self.target_name, CRED_TYPE_GENERIC, 0, ctypes.byref(cred_ptr)
        )
        if not result:
            err = _kernel32.GetLastError()
            if err == 1168:  # ERROR_NOT_FOUND
                return None
            raise CredentialStoreError(f"CredReadW failed with error {err}")

        try:
            cred = cred_ptr.contents
            blob_size = cred.CredentialBlobSize
            if blob_size == 0:
                return None
            blob = ctypes.string_at(cred.CredentialBlob, blob_size)
            text = blob.decode("utf-16-le")
            parts = text.split("\0")
            if len(parts) < 5:
                return None

            access_token = parts[0]
            refresh_token = parts[1] or None
            refresh_token_expires_in = (
                int(parts[2]) if parts[2] else None
            )
            expires_in = int(parts[3]) if parts[3] else None
            scope = parts[4]
            client_id = parts[5] if len(parts) > 5 and parts[5] else None
            obtained_at = (
                float(parts[6]) if len(parts) > 6 and parts[6] else None
            )

            return {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "refresh_token_expires_in": refresh_token_expires_in,
                "expires_in": expires_in,
                "scope": scope,
                "client_id": client_id,
                "obtained_at": obtained_at,
            }
        finally:
            _advapi32.CredFree(cred_ptr)

    def delete_credentials(self) -> None:
        """Remove stored OAuth tokens from Windows Credential Manager."""
        result = _advapi32.CredDeleteW(
            self.target_name, CRED_TYPE_GENERIC, 0
        )
        if not result:
            err = _kernel32.GetLastError()
            if err == 1168:  # ERROR_NOT_FOUND - already gone
                return
            raise CredentialStoreError(f"CredDeleteW failed with error {err}")


# Global credential store instance
credential_store = CredentialStore()