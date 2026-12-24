<p align="center"><img src="assets/branding/Port2KLogo.png" alt="Port2K" width="450"></p>
<h3 align="center"> Welcome back, stranger.</h3>
<p align="center">Good times never go offline.</p>

---

# Port2K

Port2K is a nostalgic desktop instant messaging application inspired by the internet culture of the early 2000s. The project aims to combine the personality of classic instant messengers with modern software architecture, privacy, and secure communication.  

Port2K is developed as a university Python project using a client-server architecture. The application is designed to support real-time communication, persistent conversation history, a retro graphical interface, end-to-end encryption, and multimedia messaging.

## Technology Stack

- **Language:** Python 3.11
- **Networking:** TCP sockets, multithreading, JSON
- **GUI:** PySide6, Qt Style Sheets (QSS)
- **Storage:** SQLite, JSON Lines (JSONL)
- **Security:** Argon2id, TLS, X25519, Ed25519, HKDF-SHA256, AES-256-GCM
- **Multimedia:** Pillow, PySide6 GIF rendering
- **Testing & Code Quality:** unittest, Ruff
- **Version Control:** Git, GitHub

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

### Implementation

🟣 Designed an original logo, application icon and retro Y2K visual identity using Adobe Illustrator.  
🔵 Configured the Python 3.11 development environment, virtual environment and project dependencies.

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

## Phase 1 - Client-Server Architecture

**Status:** Completed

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

## Phase 1.1 - Graphical User Interface Prototype

**Status:** Completed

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

## Phase 1.3 - Contacts, Presence & Profile Management

**Status:** Completed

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

## Phase 2 - Real-Time Text Messaging

**Status:** Completed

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

## Phase 3 - Persistent Message History

**Status:** Completed

### Implementation

#### Persistent Message History

🟢 Implemented persistent local message storage using JSON Lines.  
🟢 Created independent message history files for each account.  
🟢 Stored sender IDs, recipient IDs, timestamps and message content.  
🟢 Implemented automatic history loading after authentication.  
🟢 Implemented conversation history filtering by contact ID.  
🔵 Implemented message deduplication using unique message identifiers.  
🔵 Validated message records before persistent storage.  
🔵 Preserved Unicode and multiline message content.  

#### Conversation History Interface

🟢 Integrated stored messages into graphical conversation windows.  
🟢 Implemented a dedicated message history viewer.  
🟢 Added contact selection for browsing previous conversations.  
🟣 Added a History toolbar button.  
🟣 Added a View old messages shortcut.  
🟣 Integrated automatic restoration of previous conversations.  

#### Offline Messaging

🟣 Enabled message transmission to offline contacts.  
🟣 Implemented automatic delivery of pending messages after sign-in.  
🟣 Added unread message indicators to the buddy list.  
🔵 Implemented persistent pending message storage using SQLite.  
🔵 Implemented recipient-side delivery acknowledgment.  
🔵 Implemented retry mechanisms for pending message delivery.  
🔵 Prevented duplicate message storage during repeated delivery.  

#### Security & Privacy

🔵 Maintained independent local history files for each account.  
🔵 Restricted pending message retrieval to authenticated recipients.  
🔵 Validated message ownership before local storage.  
🔵 Enforced existing friendship and blocking restrictions.  
🔵 Excluded local message history from version control.  

## Phase 4 - Graphical User Interface

**Status:** Completed

The graphical user interface was developed incrementally 
throughout the previous phases to support the visualization, 
integration and testing of each feature. The final interface 
integrates authentication, contact management, real-time 
messaging, conversation history and multimedia 
communication within a consistent retro-inspired design.

### Implementation

🟢 Implemented formatted conversation threads.  
🟢 Displayed sender names, timestamps and message content.  
🟢 Implemented message composition and transmission controls.  
🟢 Integrated recipient selection through the buddy list.  
🟢 Implemented conversation history viewing and contact filtering.  
🔵 Maintained GUI responsiveness through a dedicated network worker.  
🟣 Applied consistent retro-inspired graphical styling.  

## Phase 5 - End-to-End Encryption

**Status:** Completed

### Implementation

#### Cryptographic Utilities

🔵 Implemented X25519 asymmetric key exchange.  
🔵 Implemented HKDF-SHA256 symmetric key derivation.  
🔵 Integrated AES-256-GCM authenticated encryption.  
🔵 Implemented cryptographically secure nonce generation.  
🔵 Introduced authentication of message metadata.  

#### Client Identity & Key Management

🟢 Implemented client-side cryptographic identity generation.  
🟢 Implemented persistent local private key storage.  
🔵 Introduced X25519 and Ed25519 identity key pairs.  
🔵 Protected private keys with password-encrypted PKCS8 serialization.  
🔵 Excluded private keys from version control.  
🔵 Implemented automatic identity initialization after authentication.  

#### Public Key Distribution

🔵 Implemented persistent public key storage using SQLite.  
🔵 Introduced authenticated public key registration and retrieval.  
🔵 Restricted key retrieval to accepted contacts.  
🔵 Enforced existing contact blocking restrictions.  
🔵 Prevented unauthorized public key replacement and identity spoofing.  

#### Identity Verification

🔵 Implemented SHA-256 identity fingerprints.  
🔵 Bound identity fingerprints to permanent account identifiers.  
🔵 Implemented persistent contact identity trust storage.  
🔵 Introduced contact identity verification utilities.  
🔵 Implemented detection of unexpected public key changes.  
🔵 Derived independent symmetric keys for each conversation.  

#### Encrypted Message Transmission

🟢 Implemented client-side message encryption before transmission.  
🟢 Implemented recipient-side message decryption.  
🟢 Enabled end-to-end encrypted real-time text messaging.  
🟢 Enabled encrypted offline message delivery.  
🔵 Implemented encrypted message format validation.  
🔵 Prevented transmission of plaintext message content through the server.  
🔵 Stored pending messages in encrypted form on the server.  
🔵 Maintained delivery acknowledgment and duplicate prevention mechanisms.  

#### Message History Integration

🟢 Preserved local conversation history functionality.  
🔵 Integrated encryption and decryption with existing message logging.  
🔵 Maintained compatibility with Unicode message content.  
🔵 Preserved compatibility with existing local plaintext history files.  

#### Security & Privacy

🟢 Message content is encrypted on the sender's client and decrypted on the recipient's client.  
🔵 Private cryptographic keys remain on client devices.  
🔵 The server routes and stores encrypted message content.  
🔵 Message metadata remains authenticated and validated.  
🔵 Existing TLS protection provides an additional transport security layer.  

## Phase 6 - Multimedia Support

**Status:** Completed

### Implementation

#### Emoji Support

🟢 Implemented support for standard Unicode emojis.  
🟢 Preserved emoji content during encrypted message transmission.  
🟢 Maintained emoji compatibility with persistent message history.  

#### Animated Emoticons

🟣 Integrated an optional collection of 119 classic animated emoticons.  
🟣 Implemented automatic recognition of textual emoticon shortcuts.  
🟣 Added a graphical emoticon selection dialog.  
🟣 Implemented animated GIF rendering in conversation windows.  
🟣 Implemented animated emoticon rendering in message history.  
🔵 Implemented case-insensitive emoticon shortcut matching.  
🔵 Prioritized longer shortcuts when multiple matches overlap.  
🔵 Implemented smooth image scaling while preserving aspect ratios.  
🔵 Added graceful handling of missing emoticon assets.  
🔵 Maintained compatibility with the existing encrypted messaging protocol.  

#### Third-Party Assets & Attribution

The classic Yahoo Messenger emoticon GIFs and their shortcut mappings
were obtained from the following third-party repository:

- **Repository:** [ym_emo_fb](https://github.com/chinhodado/ym_emo_fb)
- **Repository author:** chinhodado
- **Asset collection:** 119 GIF files
- **Local directory:** `data/emoticons/yahoo/`

The graphical assets are associated with the original Yahoo Messenger
emoticon collection and were not created as part of Port2K.

The emoticon catalog integration, shortcut recognition, selection dialog
and rendering functionality were implemented specifically for Port2K.

The external assets are stored locally and are not distributed as part
of the Port2K repository. Standard Unicode emoji support remains
available without the external collection.

#### Image Transmission

🟢 Implemented PNG and JPEG image selection and transmission.  
🟢 Implemented real-time image reception and display.  
🟢 Enabled image transmission to offline contacts.  
🟣 Integrated the Photos and Attach conversation toolbar buttons.  
🟣 Implemented inline image previews in conversation windows.  
🔵 Preserved original image proportions during preview rendering.  
🔵 Preserved unfinished text drafts during image transmission.  
🔵 Maintained GUI responsiveness through the dedicated network worker.  

#### Multimedia Encryption

🟢 Implemented end-to-end encryption of image content.  
🟢 Implemented recipient-side image decryption and authentication.  
🔵 Reused existing conversation keys and AES-256-GCM encryption.  
🔵 Introduced a dedicated encrypted image payload format.  
🔵 Authenticated message metadata and multimedia payload types.  
🔵 Maintained compatibility with the existing encrypted text protocol.  
🔵 Enforced existing friendship and contact blocking restrictions.  
🔵 Implemented size-bounded pending message batches.  
🔵 Preserved encrypted offline delivery and acknowledgment mechanisms.  

#### Multimedia History

🟢 Implemented persistent image storage alongside text messages.  
🟢 Integrated image rendering into the message history viewer.  
🟢 Implemented restoration of mixed text and image conversations.  
🔵 Introduced Base64 serialization of image content in JSONL files.  
🔵 Preserved original image data in local conversation history.  
🔵 Maintained compatibility with existing text history files.  
🔵 Implemented duplicate image message prevention.  
🔵 Validated stored image records before restoring conversations.  

### Security & Privacy

🔵 Image content is encrypted on the sender's client and decrypted on the recipient's client.  
🔵 The server routes and stores encrypted image payloads.  
🔵 Message metadata and payload types are authenticated.  
🔵 Existing TLS protection provides an additional transport security layer.  
🔵 Local multimedia history remains isolated by account.  

## Security Model & Scope

Port2K implements end-to-end encrypted communication for text and image messages, combined with TLS-protected client-server connections.

- Message content is encrypted and decrypted exclusively on client devices.
- The server manages authentication, public key distribution, routing metadata and encrypted pending messages.
- Private cryptographic keys are stored locally using password-protected serialization.
- Contact identity fingerprints and key change detection support identity verification.
- Independent fingerprint verification is required to establish trust beyond server-provided public keys.
- Local conversation history is stored in decrypted form and is not encrypted at rest.
- Persistent conversation keys are used without automatic key rotation or forward secrecy.

The application focuses on secure one-to-one text and image communication. Additional communication methods and security enhancements are documented in the optional future development roadmap.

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
- [x] Phase 3 - Persistent Message History 🟢
  - [x] 3.1 - Local Message History Storage 🟢
  - [x] 3.2 - History Persistence Integration 🟢
  - [x] 3.3 - Conversation History Interface 🟢
  - [x] 3.4 - Offline Messaging 🟣
  - [x] 3.5 - Delivery Acknowledgment 🔵
  - [x] 3.6 - Unread Message Notifications 🟣
  - [x] 3.7 - Testing & Documentation 🔵
- [x] Phase 4 - Graphical User Interface 🟢
- [x] Phase 5 - End-to-End Encryption 🟢
  - [x] 5.1 - Cryptographic Utilities 🔵
  - [x] 5.2 - Client Key Generation & Secure Storage 🔵
  - [x] 5.3 - Public Key Registration & Distribution 🔵
    - [x] 5.3.1 - Public Key Validation & Database Storage 🔵
    - [x] 5.3.2 - Server Protocol & Authenticated Key Distribution 🔵
    - [x] 5.3.3 - Client Networking & Identity Registration 🔵
  - [x] 5.4 - Shared Key Derivation & Identity Verification 🔵
    - [x] 5.4.1 - Shared Key Derivation 🔵
    - [x] 5.4.2 - Identity Verification & Fingerprints 🔵
    - [x] 5.4.3 - Trusted Identity Storage & Key Change Detection 🔵
  - [x] 5.5 - Message Encryption & Decryption 🟢
  - [x] 5.6 - Encrypted Real-Time Messaging 🟢
  - [x] 5.7 - Encrypted Offline Messaging 🟢
  - [x] 5.8 - Message History Integration 🔵
  - [x] 5.9 - Final Testing & Documentation 🔵
- [x] Phase 6 - Multimedia Support 🟢
  - [x] 6.1 - Emoji & Animated Emoticon Support 🟢
    - [x] 6.1.1 - Unicode Emoji Support 🟢
    - [x] 6.1.2 - Emoticon Catalog & Shortcut Recognition 🟣
    - [x] 6.1.3 - Emoticon Picker & Animated Rendering 🟣
    - [x] 6.1.4 - History Integration & Smooth Scaling 🔵
  - [x] 6.2 - Image Transmission 🟢
    - [x] 6.2.1 - Image Format & Size Validation 🔵
    - [x] 6.2.2 - Image Message Protocol 🔵
    - [x] 6.2.3 - Server Relay & Offline Delivery 🟢
    - [x] 6.2.4 - Client Networking Integration 🔵
    - [x] 6.2.5 - Graphical Attachment Selection 🟢
    - [x] 6.2.6 - Inline Image Rendering 🟢
  - [x] 6.3 - Multimedia Encryption & History 🟢
    - [x] 6.3.1 - Image Encryption & Decryption 🟢
    - [x] 6.3.2 - Multimedia Payload Authentication 🔵
    - [x] 6.3.3 - Persistent Image History 🟢
    - [x] 6.3.4 - Multimedia History Rendering 🟢
  - [x] 6.4 - Final Testing & Documentation 🔵

## Extended Features & Future Development

#### Messaging & Conversation

- [x] Unicode emoji support 🟢
- [x] Animated emoticons 🟣
- [x] Emoticon selection dialog 🟣
- [x] Offline messaging 🟣
- [x] Persistent conversation history 🟢
- [x] Image attachments 🟢
- [ ] Buzz notifications and window shaking 🟣
- [ ] Typing indicators 🟣
- [ ] Custom message fonts, sizes and colors 🟣
- [ ] Rich text formatting 🟣
- [ ] Audibles and animated sound messages 🟣
- [ ] General file attachments 🟣
- [ ] File transfer progress and cancellation 🔵
- [ ] Drag-and-drop file sharing 🟣
- [ ] Conversation history search 🔵
- [ ] Conversation history export 🔵
- [ ] Group conversations and conferences 🟣
- [ ] Public and private chat rooms 🟣
- [ ] Broadcast messages to multiple contacts 🟣

#### Contacts & Presence

- [x] Custom avatars 🟣
- [x] Personal status messages 🟣
- [x] Invisible mode 🟣
- [x] Contact search 🟣
- [x] Friend requests 🟣
- [x] Contact blocking and unblocking 🔵
- [ ] Custom contact groups 🟣
- [ ] Contact nicknames 🟣
- [ ] Favorite contacts 🟣
- [ ] Recent contacts 🟣
- [ ] Custom presence status presets 🟣
- [ ] Automatic idle and away detection 🟣
- [ ] Invisible mode exceptions for individual contacts 🟣
- [ ] Currently listening to music status 🟣
- [ ] Birthday reminders 🟣
- [ ] Contact list import and export 🔵

#### Appearance & Personalization

- [ ] Custom themes and skins 🟣
- [ ] IMVironments-inspired interactive conversation backgrounds 🟣
- [ ] Custom conversation wallpapers 🟣
- [ ] Custom sound themes 🟣
- [ ] Animated avatars 🟣
- [ ] Customizable cartoon avatar creator 🟣
- [ ] Custom emoticon packs 🟣
- [ ] Customizable conversation toolbars 🟣
- [ ] Classic and compact buddy list layouts 🟣
- [ ] Customizable contact list appearance 🟣
- [ ] Dark mode 🔵

#### Notifications & Desktop Integration

- [x] Unread message indicators 🟣
- [ ] Sound notifications 🟣
- [ ] Contact sign-in and sign-out notifications 🟣
- [ ] Desktop notification pop-ups 🟣
- [ ] System tray integration 🟣
- [ ] Minimize to system tray 🟣
- [ ] Flashing taskbar notifications 🟣
- [ ] Per-contact notification preferences 🔵
- [ ] Do Not Disturb mode 🔵
- [ ] Automatic application startup 🔵
- [ ] Global keyboard shortcuts 🔵

#### Voice & Video Communication

- [ ] Voice messages 🟣
- [ ] Voice calls 🟣
- [ ] Webcam communication 🟣
- [ ] Video calls 🟣
- [ ] Voice conferences 🟣
- [ ] Microphone and webcam settings 🔵
- [ ] Incoming call notifications 🟣
- [ ] Call history 🔵

#### Games & Entertainment

- [ ] Multiplayer mini-game invitations 🟣
- [ ] Tic-Tac-Toe 🟣
- [ ] Checkers 🟣
- [ ] Chess 🟣
- [ ] Connect Four 🟣
- [ ] Dots and Boxes 🟣
- [ ] Battleship 🟣
- [ ] Pool and billiards 🟣
- [ ] Multiplayer card games 🟣
- [ ] Drawing and doodle games 🟣
- [ ] Collaborative drawing canvas 🟣
- [ ] Game scores and statistics 🔵
- [ ] Game rematch invitations 🟣

#### Account Management & Security

- [x] Remember ID 🟣
- [x] Password hashing 🔵
- [x] TLS-protected communication 🔵
- [x] End-to-end encrypted messaging 🟢
- [ ] Password recovery 🔵
- [ ] Password change 🔵
- [ ] Account deletion 🔵
- [ ] Email address verification 🔵
- [ ] Two-factor authentication 🔵
- [ ] Graphical identity fingerprint verification 🔵
- [ ] Encrypted local conversation history 🔵
- [ ] Secure cryptographic key backup and recovery 🔵
- [ ] Forward secrecy and automatic key rotation 🔵
- [ ] End-to-end encrypted group messaging 🔵

#### Application & Infrastructure

- [ ] Dedicated application settings window 🔵
- [ ] Persistent window positions and dimensions 🔵
- [ ] Automatic reconnection 🔵
- [ ] Configurable server connection settings 🔵
- [ ] Network bandwidth and transfer management 🔵
- [ ] Multimedia compression and thumbnail generation 🔵
- [ ] Application localization 🔵
- [ ] Cross-platform desktop support 🔵
- [ ] Standalone application installer 🔵
- [ ] Automatic application updates 🔵
- [ ] Dedicated server administration interface 🔵
