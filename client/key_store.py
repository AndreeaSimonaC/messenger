"""Manage persistent client-side cryptographic identities."""

from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
)

from shared.key_validation import encode_public_key
from shared.message_validation import validate_identifier

ROOT_DIR = Path(__file__).resolve().parents[1]
KEYS_DIR = ROOT_DIR / "data" / "keys"

PrivateKey = X25519PrivateKey | Ed25519PrivateKey


@dataclass(frozen=True)
class ClientIdentity:
    """Represent an account's cryptographic identity."""

    exchange_key: X25519PrivateKey
    signing_key: Ed25519PrivateKey
    def public_keys(self) -> dict[str, str]:
        """Export public keys for server registration."""
        return {
            "exchange_key": encode_public_key(
                self.exchange_key.public_key().public_bytes_raw(),
            ),
            "signing_key": encode_public_key(
                self.signing_key.public_key().public_bytes_raw(),
            ),
        }

class KeyStore:
    """Manage private keys belonging to one account."""

    def __init__(
        self,
        user_id: str,
        root: Path = KEYS_DIR,
    ) -> None:
        """Initialize the account-specific key store."""
        validate_identifier(user_id, "user ID")

        self.directory = root / user_id
        self.exchange_path = self.directory / "exchange.pem"
        self.signing_path = self.directory / "signing.pem"

    def exists(self) -> bool:
        """Check whether both private keys exist."""
        return (
            self.exchange_path.is_file()
            and self.signing_path.is_file()
        )

    def _save_key(
        self,
        path: Path,
        key: PrivateKey,
        password: bytes,
    ) -> None:
        """Serialize and protect a private key."""
        content = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=(
                serialization.BestAvailableEncryption(password)
            ),
        )

        with path.open("xb") as file:
            file.write(content)

    def generate(self, password: bytes) -> ClientIdentity:
        """Generate and persist a new cryptographic identity."""
        if not password:
            raise ValueError("A key password is required.")

        if self.exchange_path.exists() or self.signing_path.exists():
            raise FileExistsError("Identity keys already exist.")

        identity = ClientIdentity(
            exchange_key=X25519PrivateKey.generate(),
            signing_key=Ed25519PrivateKey.generate(),
        )

        self.directory.mkdir(parents=True, exist_ok=True)

        self._save_key(
            self.exchange_path,
            identity.exchange_key,
            password,
        )
        self._save_key(
            self.signing_path,
            identity.signing_key,
            password,
        )

        return identity

    def load(self, password: bytes) -> ClientIdentity:
        """Load and decrypt an existing cryptographic identity."""
        if not self.exists():
            raise FileNotFoundError("Identity keys are missing.")

        exchange_key = serialization.load_pem_private_key(
            self.exchange_path.read_bytes(),
            password=password,
        )

        signing_key = serialization.load_pem_private_key(
            self.signing_path.read_bytes(),
            password=password,
        )

        if not isinstance(exchange_key, X25519PrivateKey):
            raise ValueError("Invalid exchange key.")

        if not isinstance(signing_key, Ed25519PrivateKey):
            raise ValueError("Invalid signing key.")

        return ClientIdentity(exchange_key, signing_key)

    def load_or_create(self, password: bytes) -> ClientIdentity:
        """Load an existing identity or generate a new one."""
        if self.exists():
            return self.load(password)

        return self.generate(password)
