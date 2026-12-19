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


### Feature Legend

- 🟢 **Core Requirement** - Mandatory project functionality.
- 🟣 **Nostalgia Extra** - Classic messenger-inspired functionality.
- 🔵 **Technical Extra** - Additional technical functionality.

## Development Roadmap

## Phase 0 - Project Initialization

**Status:** Completed

### Objective

Establish a maintainable and modular foundation for the Port2K desktop messaging application before implementing its core functionality.

### Implementation

#### Visual Identity

🟣 Designed an original logo and application icon using Adobe Illustrator.  
🟣 Established a retro Y2K visual direction inspired by early instant messaging applications.  
🟣 Exported transparent PNG assets for future GUI integration.  

#### Development Environment

🔵 Configured Visual Studio Code on Windows.  
🔵 Selected Python 3.11 for compatibility with future external dependencies.  
🔵 Created an isolated virtual environment (`.venv`).  
🔵 Configured the Python interpreter in VS Code.  
🔵 Created `requirements.txt` for dependency management.  

The initial Python installation was based on MSYS2/MinGW. It was replaced as the project interpreter with native Windows Python to reduce potential compatibility issues with binary packages such as PySide6 and cryptography.

#### Project Structure

🔵 `assets/`: visual and multimedia resources  
🔵 `client/`: client-side application logic  
🔵 `server/`: server-side connection management and message routing  
🔵 `shared/`: common protocol and utilities  
🔵 `tests/`: automated application tests  
🔵 `docs/`: technical documentation  

Python packages were initialized using
`__init__.py` files.

#### Architecture Planning

Defined a centralized client-server architecture where multiple independent clients communicate through a central TCP server.
The server will manage connections and route messages, while clients will handle the graphical interface, local history and encryption.

#### Version Control

🟢 Configured the GitHub repository.  
🔵 Created a `.gitignore` file to exclude virtual environments, generated files, private keys, local user data and development artifacts.  
🟢 Established an incremental development roadmap.  
🟢 Created and pushed the initial project commit.  

### Validation

🔵 Verified Python and Git installations.  
🔵 Created and activated the virtual environment.  
🔵 Successfully imported the required standard library modules: socket, threading, json, uuid and logging.  
🔵 Verified that the virtual environment was excluded from Git.  
🟢 Successfully committed and pushed the initial project structure to GitHub.  

### Result
A structured, documented and version-controlled development environment, ready for the implementation of Phase 1.

## Phase 1 - Client-Server Architecture

**Status:** Completed

### Objective

Implement a functional multi-client networking architecture capable of accepting simultaneous connections, assigning unique client identifiers and managing the connection lifecycle.

### Implementation

#### TCP Server

🟢 Implemented a centralized TCP server using Python sockets.  
🟢 Introduced concurrent client handling using one thread per connection.  
🟢 Assigned temporary UUID-based identifiers to connected clients.  
🔵 Implemented a thread-safe client registry using synchronization locks.  
🟢 Implemented connection handling, disconnection and resource cleanup.  
🔵 Added server-side logging for connection events.  

#### Client Networking

🔵 Implemented the MessengerClient class independently of the graphical interface.  
🟢 Added connection, ping and disconnection operations.  
🔵 Implemented connection timeout and communication error handling.  
🔵 Created a temporary command-line interface for manual networking tests.  

#### Communication Protocol

🔵 Defined a shared JSON-based communication protocol.  
🔵 Implemented UTF-8 message serialization and deserialization.  
🔵 Introduced length-prefixed TCP message framing using a four-byte header.  
🔵 Implemented fragmented message reconstruction.  
🔵 Added welcome, ping, pong, disconnect and error message types.  

#### Code Quality and Documentation

🟢 Established PEP 8 style and formatting conventions.  
🟢 Added PEP 257 docstrings to modules, classes, methods and functions.  
🔵 Introduced type annotations throughout the implementation.  
🔵 Configured Ruff using pyproject.toml.  
🔵 Created requirements-dev.txt for development dependencies.  

### Validation

🟢 Verified simultaneous client connections.  
🟢 Verified unique client identifiers.  
🔵 Tested JSON serialization and consecutive message transmission.  
🔵 Tested fragmented TCP message reception.  
🔵 Verified connection registry cleanup.  
🔵 Successfully passed automated networking tests and Ruff checks.  

### Result

A functional, modular and documented client-server architecture supporting concurrent client connections, ready for graphical integration and real-time messaging.

## Phase 1.1 - Graphical User Interface Prototype

**Status:** Completed

### Objective

Establish the graphical foundation of Port2K while maintaining a clear separation between the user interface, networking and server-side functionality.

### Implementation

#### Graphical Framework

🟢 Integrated PySide6 as the desktop GUI framework.  
🔵 Established a dedicated client/gui package.  
🔵 Implemented an application controller responsible for window navigation.  
🟣 Defined a reusable graphical theme using Qt Style Sheets (QSS).  
🟣 Integrated the original Port2K logo and application icon.  

#### Sign-In Window

🟣 Designed a retro-inspired sign-in interface.  
🟣 Implemented username and password input fields.  
🟣 Added Remember ID and Invisible Mode controls.  
🔵 Implemented local input validation.  
🟣 Added navigation to account registration and buddy list preview.  

#### Registration Window

🟣 Implemented a dedicated account registration interface.  
🟣 Added display name, username, email and password fields.  
🔵 Implemented local validation and password confirmation.  
🟣 Added navigation back to the sign-in window.  

#### Buddy List Prototype

🟣 Designed the main messenger window and user profile section.  
🟣 Implemented a presence status selector with custom status indicators.  
🟣 Added expandable contact groups and demonstration contacts.  
🟣 Implemented contact filtering through a search field.  
🟣 Created an activity toolbar for future messenger features.  
🟣 Added messenger, contacts, actions and help menus.  
🔵 Established placeholders for future messaging and contact operations.  

#### Visual Identity

🟣 Applied a custom green and cream color palette.  
🟣 Established a consistent early-2000s-inspired visual language.  
🟣 Implemented an original interface inspired by classic desktop instant messengers.  
🟣 Preserved Port2K's independent branding and graphical identity.  

### Validation

🔵 Verified window navigation and graphical application startup.  
🔵 Tested local registration and sign-in form validation.  
🟣 Verified contact filtering and expandable contact groups.  
🟣 Tested theme application and branding asset integration.  
🔵 Verified that the GUI prototype passed Ruff checks.  

### Result

A functional desktop GUI prototype with sign-in, registration and buddy list windows, ready for integration with persistent accounts and server-side authentication.


## Phase 1.2 - Database & Authentication

**Status:** Completed

### Implementation

🔵 Implemented persistent user account storage using SQLite.  
🔵 Introduced permanent UUID-based account identifiers.  
🔵 Implemented server-side registration and credential validation.  
🔵 Integrated Argon2id password hashing with automatically generated salts.  
🔵 Secured client-server communication using TLS and verified development certificates.  
🔵 Extended the JSON protocol with signup, login and logout requests.  
🔵 Implemented connection-based authenticated sessions.  
🔵 Integrated the authentication system with the PySide6 graphical interface.  
🟣 Implemented persistent Remember ID preferences using QSettings.  
🟣 Added initial invisible sign-in support.  
🟣 Displayed authenticated user profiles in the buddy list.  
🔵 Introduced a dedicated network worker using QThread to maintain GUI responsiveness.  
🔵 Added automated database, authentication and TLS tests.  

### Security and Privacy

🔵 Plaintext passwords are not stored in the database.  
🔵 Database files and private TLS keys are excluded from version control.  
🔵 Network requests use parameterized SQL operations through the server.  
🔵 Passwords are not retained by the Remember ID feature.  

### Result

A functional desktop messaging client with persistent accounts, secure client-server communication, graphical registration, authentication and sign-out functionality.

Advanced session management, login throttling, connection monitoring and contact presence will be addressed in subsequent development stages.


## Phase 1.3 - Contacts, Presence & Profile Management

**Status:** Completed

### Objective

Extend the authenticated client-server architecture with persistent friendships, presence management, customizable user profiles and contact privacy controls.

### Implementation

#### Session Management & Connection Monitoring

🔵 Implemented a thread-safe authenticated session registry.  
🔵 Prevented simultaneous authentication of the same account.  
🔵 Added heartbeat-based connection monitoring.  
🔵 Implemented automatic detection of disconnected clients.  
🔵 Added server-side idle connection timeouts.  
🔵 Introduced login rate limiting.  

#### Contact Management

🔵 Implemented persistent friendships using SQLite.  
🟣 Added user search by unique Port2K ID.  
🟣 Implemented outgoing and incoming friend requests.  
🟣 Added friend request acceptance and rejection.  
🟣 Integrated persistent friendships into the graphical buddy list.  
🔵 Implemented contact removal, blocking and unblocking.  
🔵 Prevented friendship requests between blocked accounts.  

#### Presence Management

🟣 Implemented Available, Busy, Away and Invisible statuses.  
🟣 Added automatic detection of offline contacts.  
🔵 Implemented periodic contact presence synchronization.  
🔵 Protected the presence information of invisible users.  
🟣 Added customizable personal status messages.  

#### Profile Management

🟣 Implemented editable display names.  
🟣 Added custom profile pictures.  
🔵 Implemented image validation, resizing and normalization.  
🔵 Stored profile information persistently in SQLite.  
🟣 Displayed contact avatars and presence indicators.  
🟣 Added public contact profile viewing.  

#### Graphical User Interface

🟣 Integrated contact search and friend request dialogs.  
🟣 Implemented dynamic buddy list updates.  
🟣 Added profile editing and avatar selection.  
🟣 Added contact context menus.  
🔵 Implemented a blocked contacts management dialog.  
🔵 Maintained GUI responsiveness through a dedicated network worker.  

#### Security & Privacy

🔵 Enforced server-side authentication and authorization.  
🔵 Used parameterized SQL queries.  
🔵 Validated incoming request data.  
🔵 Maintained TLS-protected client-server communication.  
🔵 Implemented persistent contact privacy restrictions.  
🔵 Protected private account information from other users.  

### Validation

🔵 Automated database and networking tests.  
🔵 Authentication and session lifecycle tests.  
🔵 Friendship and presence synchronization tests.  
🔵 Profile and avatar validation tests.  
🔵 Contact removal and blocking tests.  
🔵 Manual testing using multiple graphical clients.  
🟢 PEP 8 and PEP 257 compliance checks using Ruff.  

### Current Limitations

Presence and contact updates currently use periodic polling. Event-driven communication will be introduced in Phase 2.

TLS protects client-server communication. End-to-end message encryption will be implemented in Phase 5.

### Result

A functional multi-client desktop application supporting persistent accounts, friendships, presence management, customizable profiles and contact privacy controls.

The application is ready for real-time message transmission.

## Phase 2 - Real-Time Text Messaging

**Status:** Completed

### Objective

Enable authenticated clients to exchange text messages in real time
through the central server and interact through graphical conversation
windows.

### Implementation

#### Communication Protocol

🔵 Introduced unique request and response identifiers.  
🔵 Implemented asynchronous server-side event delivery.  
🔵 Implemented client-side event handling.  
🔵 Maintained thread-safe network communication.  

#### Message Transmission

🟢 Implemented real-time text message transmission through the server.  
🟢 Implemented message routing using unique recipient identifiers.  
🟢 Implemented real-time message reception.  
🔵 Assigned unique UUIDs to individual messages.  
🔵 Included UTC timestamps and participant identifiers in messages.  
🔵 Implemented message content and metadata validation.  
🔵 Implemented message transmission error handling.  

#### Graphical Conversation Interface

🟢 Implemented graphical conversation windows.  
🟢 Integrated message composition and transmission controls.  
🟢 Displayed incoming messages in real time.  
🟢 Integrated recipient selection through the buddy list.  
🟢 Displayed formatted sender names, timestamps and message content.  
🟣 Implemented independent conversation windows for multiple contacts.  
🟣 Designed a tabbed conversation interface prototype.  
🟣 Applied retro Port2K conversation styling.  
🟣 Displayed participant avatars and presence information.  
🟣 Added keyboard shortcuts for message composition.  

#### Security & Privacy

🔵 Restricted messaging to authenticated clients.  
🔵 Enforced accepted friendship requirements.  
🔵 Prevented communication between blocked accounts.  
🔵 Prevented sender identity spoofing.  
🔵 Maintained TLS-protected message transmission.  

### Validation

🔵 Automated message validation tests.  
🔵 Automated protocol and message routing tests.  
🔵 Manual testing using multiple graphical clients.  
🔵 Verified real-time message transmission and reception.  
🟢 PEP 8 and PEP 257 compliance checks using Ruff.  

### Current Limitations

Conversation messages are currently stored in memory during the active
session. Persistent message history will be implemented in Phase 3.

TLS protects message transmission between clients and the server.
End-to-end encryption will be implemented in Phase 5.

The tabbed conversation interface and additional messenger activities
are currently graphical prototypes.

### Result

A functional real-time messaging application that allows authenticated
clients to send and receive text messages through independent graphical
conversation windows.

## Development Progress

- [x] Phase 0 - Project Initialization 🔵
- [x] Phase 1 - Client-Server Architecture 🟢
  - [x] Phase 1.1 - Desktop GUI Prototype 🟣
  - [x] Phase 1.2 - Database & Authentication 🔵
  - [x] Phase 1.3 - Contacts, Presence & Profiles 🟣
    - [x] 1.3.1 - Session Registry 🔵
    - [x] 1.3.2 - Connection Monitoring 🔵
    - [x] 1.3.3 - Friendship Database 🔵
    - [x] 1.3.4 - Search & Add Contacts 🟣
    - [x] 1.3.5 - Friend Requests 🟣
    - [x] 1.3.6 - Buddy List 🟣
    - [x] 1.3.7 - Contact Presence 🟣
    - [x] 1.3.8 - Presence Management 🟣
    - [x] 1.3.9 - Personal Status Messages 🟣
    - [x] 1.3.10 - Profile & Avatar 🟣
    - [x] 1.3.11 - Remove & Block Contacts 🔵
    - [x] 1.3.12 - Final Testing & Documentation 🔵
- [x] Phase 2 - Real-Time Text Messaging 🟢
  - [x] 2.1 - Request & Response Identifiers 🔵
  - [x] 2.2 - Asynchronous Event Delivery 🔵
  - [x] 2.3 - Real-Time Message Routing 🟢
  - [x] 2.4 - Message Validation 🔵
  - [x] 2.5 - Conversation Interface 🟢
  - [x] 2.6 - Messaging GUI Integration 🟢
  - [x] 2.7 - Testing & Documentation 🔵
- [ ] Phase 3 - Persistent Message History 🟢
- [ ] Phase 4 - Graphical User Interface 🟢
- [ ] Phase 5 - End-to-End Encryption 🟢
- [ ] Phase 6 - Multimedia Support 🟢

### Optional Future Features

- [ ] Buzz notifications 🟣
- [ ] Animated emoticons 🟣
- [ ] Custom avatars 🟣
- [ ] Personal status messages 🟣
- [ ] Custom themes and skins 🟣
- [ ] Sound notifications 🟣
- [ ] Offline messaging 🟣
- [ ] Multiplayer mini-games 🟣
- [ ] Webcam communication 🟣
- [ ] Password recovery 🔵
