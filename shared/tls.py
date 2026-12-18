"""Configure secure TLS contexts for Port2K connections."""

import ssl
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
CERT_DIR = ROOT_DIR / "certs"

CERT_PATH = CERT_DIR / "server.crt"
KEY_PATH = CERT_DIR / "server.key"


def create_server_context(
    cert_path: Path = CERT_PATH,
    key_path: Path = KEY_PATH,
) -> ssl.SSLContext:
    """Create a TLS context for accepting client connections.

    Args:
        cert_path: Path to the server certificate.
        key_path: Path to the server private key.

    Returns:
        Configured server-side TLS context.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(str(cert_path), str(key_path))

    return context


def create_client_context(
    cert_path: Path = CERT_PATH,
) -> ssl.SSLContext:
    """Create a TLS context that verifies the server certificate.

    Args:
        cert_path: Path to the trusted server certificate.

    Returns:
        Configured client-side TLS context.
    """
    context = ssl.create_default_context(cafile=str(cert_path))
    context.minimum_version = ssl.TLSVersion.TLSv1_2

    return context
