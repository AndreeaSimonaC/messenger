"""Generate a development TLS certificate for the Port2K server."""

from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from shared.tls import CERT_DIR


def generate_certificate(directory: Path = CERT_DIR) -> None:
    """Generate a self-signed certificate and private key.

    Args:
        directory: Destination directory for the generated files.

    Raises:
        FileExistsError: If certificate files already exist.
    """
    directory.mkdir(parents=True, exist_ok=True)

    cert_path = directory / "server.crt"
    key_path = directory / "server.key"

    if cert_path.exists() or key_path.exists():
        raise FileExistsError("Certificate files already exist.")

    key = rsa.generate_private_key(
        public_exponent=65537, key_size=2048,
    )

    subject = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "Port2K Local Server"),
    ])

    now = datetime.now(timezone.utc)

    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(
            x509.BasicConstraints(ca=False, path_length=None),
            critical=True,
        )
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("localhost"),
                x509.IPAddress(ip_address("127.0.0.1")),
            ]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )

    key_path.write_bytes(key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ))

    cert_path.write_bytes(
        certificate.public_bytes(serialization.Encoding.PEM),
    )


def main() -> None:
    """Generate development certificate files."""
    generate_certificate()
    print("Port2K TLS certificate generated successfully.")


if __name__ == "__main__":
    main()
