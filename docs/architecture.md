# Port2K Architecture

## Overview

Port2K uses a centralized client-server architecture.

Multiple clients connect to a central server using TCP sockets.

## Server Responsibilities

- Accept incoming client connections.
- Manage multiple simultaneous clients.
- Maintain a registry of connected clients.
- Assign or validate unique client identifiers.
- Route messages to their intended recipients.
- Handle client disconnections.

## Client Responsibilities

- Connect to the server.
- Send and receive messages.
- Manage local conversation history.
- Provide a graphical user interface.
- Manage encryption keys locally.
- Handle multimedia messages.

## Shared Components

The shared package contains components used by both the server and the client.

- Communication protocol
- Message types
- Shared constants

## Communication Protocol

The initial communication protocol will use TCP transport and JSON-encoded messages.
Message framing, validation, and error handling will be defined during Phase 1.

## Security

End-to-end encryption will be introduced during Phase 5.

Earlier development versions must not be considered secure for private communication.

## Design Principles

- Separation of concerns
- Modular architecture
- Incremental development
- Clear documentation
- Testable components
- PEP 8 coding conventions

## End-to-End Encryption

### Cryptographic Architecture

Port2K uses client-side cryptographic operations to
protect private message content.

The encryption architecture uses:

- X25519 for key agreement.
- HKDF-SHA256 for symmetric key derivation.
- AES-256-GCM for authenticated encryption.
- Random 96-bit nonces for individual messages.
- Associated data for message metadata authentication.

Cryptographic operations are implemented in
`client/encryption.py`.

Private keys and plaintext message content must not
be transmitted to the server.

TLS remains responsible for protecting client-server
communication.

### Current Implementation

The cryptographic utilities support key generation,
shared key derivation, encryption and authenticated
decryption.

Public key distribution, identity verification,
secure key storage and messaging integration will
be implemented in subsequent phases.

End-to-end encryption is not yet active in the
messaging system.