<p align="center">
  <img src="assets/branding/Port2KLogo.png"
       alt="Port2K" width="450">
</p>

<h3 align="center">
  Welcome back, stranger.
</h3>

<p align="center">
  The internet grew up. We didn't have to.
</p>

---

# Port2K

Port2K is a nostalgic desktop instant messaging application inspired by the internet culture of the early 2000s. The project aims to combine the personality of classic instant messengers with modern software architecture, privacy, and secure communication.

## About

Port2K is developed as a university Python project using a client-server architecture. The application is designed to support real-time communication, persistent conversation history, a retro graphical interface, end-to-end encryption, and multimedia messaging.

## Technology Stack

### Currently Implemented

- Python 3.11
- TCP sockets
- Multithreading
- JSON
- PySide6
- Qt Style Sheets (QSS)
- SQLite
- Argon2id (argon2-cffi)
- TLS (ssl)
- Cryptography
- unittest
- Ruff
- Git and GitHub

### Planned

- End-to-end encryption
- Pillow for image processing
- Multimedia messaging

## Development Setup

Create a virtual environment:

    python -m venv .venv

Activate it on Windows:

    .\.venv\Scripts\Activate.ps1

Install project dependencies:

    python -m pip install -r requirements.txt


## Development Roadmap

## Phase 0 — Project Initialization

**Status:** Completed

### Objective

Establish a maintainable and modular foundation for the Port2K desktop messaging application before implementing its core functionality.

### Implementation

#### Visual Identity

- Designed an original logo and application icon using Adobe Illustrator.
- Established a retro Y2K visual direction inspired by early instant messaging applications.
- Exported transparent PNG assets for future GUI integration.

#### Development Environment

- Configured Visual Studio Code on Windows.
- Selected Python 3.11 for compatibility with future external dependencies.
- Created an isolated virtual environment (`.venv`).
- Configured the Python interpreter in VS Code.
- Created `requirements.txt` for dependency management.

The initial Python installation was based on MSYS2/MinGW. It was replaced as the project interpreter with native Windows Python to reduce potential compatibility issues with binary packages such as PySide6 and cryptography.

#### Project Structure

- `assets/`: visual and multimedia resources
- `client/`: client-side application logic
- `server/`: server-side connection management and message routing
- `shared/`: common protocol and utilities
- `tests/`: automated application tests
- `docs/`: technical documentation

Python packages were initialized using
`__init__.py` files.

#### Architecture Planning

Defined a centralized client-server architecture where multiple independent clients communicate through a central TCP server.
The server will manage connections and route messages, while clients will handle the graphical interface, local history and encryption.

#### Version Control

- Configured the GitHub repository.
- Created a `.gitignore` file to exclude virtual environments, generated files, private keys, local user data and development artifacts.
- Established an incremental development roadmap.
- Created and pushed the initial project commit.

### Validation

- Verified Python and Git installations.
- Created and activated the virtual environment.
- Successfully imported the required standard library modules: socket, threading, json, uuid and logging.
- Verified that the virtual environment was excluded from Git.
- Successfully committed and pushed the initial project structure to GitHub.

### Result
A structured, documented and version-controlled development environment, ready for the implementation of Phase 1.

## Phase 1 — Client-Server Architecture

**Status:** Completed

### Objective

Implement a functional multi-client networking architecture capable of accepting simultaneous connections, assigning unique client identifiers and managing the connection lifecycle.

### Implementation

#### TCP Server

- Implemented a centralized TCP server using Python sockets.
- Introduced concurrent client handling using one thread per connection.
- Assigned temporary UUID-based identifiers to connected clients.
- Implemented a thread-safe client registry using synchronization locks.
- Implemented connection handling, disconnection and resource cleanup.
- Added server-side logging for connection events.

#### Client Networking

- Implemented the MessengerClient class independently of the graphical interface.
- Added connection, ping and disconnection operations.
- Implemented connection timeout and communication error handling.
- Created a temporary command-line interface for manual networking tests.

#### Communication Protocol

- Defined a shared JSON-based communication protocol.
- Implemented UTF-8 message serialization and deserialization.
- Introduced length-prefixed TCP message framing using a four-byte header.
- Implemented fragmented message reconstruction.
- Added welcome, ping, pong, disconnect and error message types.

#### Code Quality and Documentation

- Established PEP 8 style and formatting conventions.
- Added PEP 257 docstrings to modules, classes, methods and functions.
- Introduced type annotations throughout the implementation.
- Configured Ruff using pyproject.toml.
- Created requirements-dev.txt for development dependencies.

### Validation

- Verified simultaneous client connections.
- Verified unique client identifiers.
- Tested JSON serialization and consecutive message transmission.
- Tested fragmented TCP message reception.
- Verified connection registry cleanup.
- Successfully passed automated networking tests and Ruff checks.

### Result

A functional, modular and documented client-server architecture supporting concurrent client connections, ready for graphical integration and real-time messaging.

## Phase 1.1 — Graphical User Interface Prototype

**Status:** Completed

### Objective

Establish the graphical foundation of Port2K while maintaining a clear separation between the user interface, networking and server-side functionality.

### Implementation

#### Graphical Framework

- Integrated PySide6 as the desktop GUI framework.
- Established a dedicated client/gui package.
- Implemented an application controller responsible for window navigation.
- Defined a reusable graphical theme using Qt Style Sheets (QSS).
- Integrated the original Port2K logo and application icon.

#### Sign-In Window

- Designed a retro-inspired sign-in interface.
- Implemented username and password input fields.
- Added Remember ID and Invisible Mode controls.
- Implemented local input validation.
- Added navigation to account registration and buddy list preview.

#### Registration Window

- Implemented a dedicated account registration interface.
- Added display name, username, email and password fields.
- Implemented local validation and password confirmation.
- Added navigation back to the sign-in window.

#### Buddy List Prototype

- Designed the main messenger window and user profile section.
- Implemented a presence status selector with custom status indicators.
- Added expandable contact groups and demonstration contacts.
- Implemented contact filtering through a search field.
- Created an activity toolbar for future messenger features.
- Added messenger, contacts, actions and help menus.
- Established placeholders for future messaging and contact operations.

#### Visual Identity

- Applied a custom green and cream color palette.
- Established a consistent early-2000s-inspired visual language.
- Implemented an original interface inspired by classic desktop instant messengers.
- Preserved Port2K's independent branding and graphical identity.

### Validation

- Verified window navigation and graphical application startup.
- Tested local registration and sign-in form validation.
- Verified contact filtering and expandable contact groups.
- Tested theme application and branding asset integration.
- Verified that the GUI prototype passed Ruff checks.

### Result

A functional desktop GUI prototype with sign-in, registration and buddy list windows, ready for integration with persistent accounts and server-side authentication.


## Phase 1.2 — Database & Authentication

**Status:** Completed

### Implementation

- Implemented persistent user account storage using SQLite.
- Introduced permanent UUID-based account identifiers.
- Implemented server-side registration and credential validation.
- Integrated Argon2id password hashing with automatically generated salts.
- Secured client-server communication using TLS and verified development certificates.
- Extended the JSON protocol with signup, login and logout requests.
- Implemented connection-based authenticated sessions.
- Integrated the authentication system with the PySide6 graphical interface.
- Implemented persistent Remember ID preferences using QSettings.
- Added initial invisible sign-in support.
- Displayed authenticated user profiles in the buddy list.
- Introduced a dedicated network worker using QThread to maintain GUI responsiveness.
- Added automated database, authentication and TLS tests.

### Security and Privacy

- Plaintext passwords are not stored in the database.
- Database files and private TLS keys are excluded from version control.
- Network requests use parameterized SQL operations through the server.
- Passwords are not retained by the Remember ID feature.

### Result

A functional desktop messaging client with persistent accounts, secure client-server communication, graphical registration, authentication and sign-out functionality.

Advanced session management, login throttling, connection monitoring and contact presence will be addressed in subsequent development stages.


## Development Progress

### Core Project Phases

- [x] Phase 0 — Project Initialization
- [x] Phase 1 — Client-Server Architecture
- [x] Phase 1.1 — Graphical User Interface Prototype
- [x] Phase 1.2 — Database & Authentication
- [ ] Phase 1.3 — Sessions, Friends, Profiles & Presence
- [ ] Phase 2 — Real-Time Text Messaging
- [ ] Phase 3 — Persistent Message History
- [ ] Phase 4 — Complete Graphical User Interface
- [ ] Phase 5 — End-to-End Encryption
- [ ] Phase 6 — Multimedia Support

### Optional Future Features

- [ ] Buzz notifications
- [ ] Animated emoticons
- [ ] Custom avatars
- [ ] Personal status messages
- [ ] Custom themes and skins
- [ ] Sound notifications
- [ ] Offline messaging
- [ ] Multiplayer mini-games
- [ ] Webcam communication
- [ ] Password recovery
