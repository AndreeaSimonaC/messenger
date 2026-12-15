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

## Planned Technology Stack

- Python, TCP sockets, Threading, JSON, PySide6, Cryptography, Pillow, Git and GitHub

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

## Next:
- [ ] Phase 1 - Client-server architecture
- [ ] Phase 2 - Real-time text messaging
- [ ] Phase 3 - Persistent message history
- [ ] Phase 4 - Graphical user interface
- [ ] Phase 5 - End-to-end encryption
- [ ] Phase 6 - Multimedia support
