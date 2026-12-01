# Janus

A full-stack, real-time messenger inspired by WhatsApp: 1-on-1 and group chat, file sharing, presence, read receipts and WebRTC calling, built from scratch with Python and vanilla JavaScript.

🔗 **Live demo:** https://janus-9vfj.onrender.com

> Hosted on Render's free tier with a TiDB Cloud database. The first load after it's been idle can take up to a minute while the server wakes up.

> Still under active development (started May 2026). Core messaging works; see **What to fix** and **Roadmap** for what's next.

## Features

- Registration and login with hashed passwords (Werkzeug)
- Real-time 1-on-1 messaging over WebSockets, no page reloads
- Group chat: create groups from your contacts; the creator can add, kick and delete
- Contacts: add by phone number, delete, block, mute
- Photo sharing, emoji picker, GIFs and stickers (GIPHY)
- Read receipts (sent / read) and unread highlights in the chat list
- Online/offline presence with last-seen timestamps
- Browser notifications with a sound when the tab is in the background
- Light and dark mode, saved per user
- WebRTC audio/video calls (partly working, see What to fix)
- Security: all user text is escaped before display (no HTML injection); group reads, posts and management are checked against membership on the server

## Stack

- **Backend:** Python, Flask, Flask-SocketIO (WebSockets), MySQL
- **Frontend:** Vanilla JavaScript (ES modules), Jinja2 templates, custom CSS — no framework
- **Real-time:** Socket.IO for messaging, presence and call signaling; WebRTC for audio/video
- **Hosting:** Render (Flask app with Socket.IO) and TiDB Cloud (MySQL-compatible database)

## Project structure

```text
Janus/
├── app.py                  Flask app, main chat page, theme setting, all Socket.IO events
├── db.py                   Opens a MySQL/TiDB connection from environment variables (TLS optional)
├── schema.sql              Creates the messenger database and its 5 tables
├── requirements.txt        Python dependencies
├── .env.example            Template for the local .env file
├── routes/
│   ├── auth.py             Register, log in, log out
│   ├── contacts.py         Add, delete, block and mute contacts
│   └── messages.py         Chat history, uploads, read status, groups and group permission checks
├── templates/
│   ├── login.html          Login page
│   ├── register.html       Registration page
│   └── index.html          Main chat screen: contact list, chat window, modals and panels
└── static/
    ├── style.css           All styling, including light and dark themes
    ├── chat.js             Entry point: connects Socket.IO, starts every module, group modal, settings and theme
    ├── chat-ui.js          Renders chats and messages, escapes user text, presence, contact menus, group actions
    ├── chat-messages.js    Sends text, media and uploads; receives messages; typing events; notifications
    ├── chat-contacts.js    "Add contact" side panel
    ├── chat-media.js       Emoji picker, GIF and sticker search (GIPHY)
    ├── chat-rtc.js         WebRTC audio/video calls: camera/mic, peer connection, call screen
    └── uploads/            Uploaded files, plus the notification icon and sound
```

### Backend files

| File | What it does |
|---|---|
| `app.py` | Creates the Flask app and Socket.IO server (threading mode). Serves `/` and `/index` (loads contacts, last message, unread count and groups), `/update_theme`, and every Socket.IO event listed below. |
| `db.py` | `get_db_connection()` reads `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and turns on certificate-verified TLS when `DB_SSL=true` (required by TiDB Cloud). |
| `routes/auth.py` | `/register` validates the username (3–30 letters, numbers, `.`, `-`, `_`), hashes the password and logs the user in. `/login` checks the password hash and shows one generic error for any failure. `/logout` clears the session. |
| `routes/contacts.py` | `/add_contact` finds a user by phone number (or creates a placeholder account for a number that isn't registered yet). Also `/delete_contact`, `/block_contact` and `/mute_contact`. |
| `routes/messages.py` | 1-on-1 history, `/upload`, `/delete_chat`, `/status` (marks messages read), group history, `/groups/create`, `/groups/<id>/manage_member`, `/groups/<id>/delete`, plus the group permission helpers used by `app.py`. |

### HTTP routes

| Method | Route | Purpose |
|---|---|---|
| GET/POST | `/login`, `/register` | Auth pages and form handling |
| GET | `/logout` | End the session |
| GET | `/`, `/index` | Redirect to login, or show the main chat screen |
| POST | `/update_theme` | Save light or dark mode |
| GET | `/messages/<user_id>` | 1-on-1 chat history |
| GET | `/messages/group/<group_id>` | Group history (members only) |
| POST | `/upload` | Upload an image or PDF |
| POST | `/status/<sender_id>` | Mark a contact's messages as read |
| POST | `/delete_chat/<contact_id>` | Delete a 1-on-1 conversation |
| POST | `/add_contact`, `/delete_contact/<id>`, `/block_contact/<id>`, `/mute_contact/<id>` | Contact management |
| POST | `/groups/create` | Create a group from your contacts |
| POST | `/groups/<id>/manage_member` | Add or kick a member (creator only) |
| POST | `/groups/<id>/delete` | Delete a group (creator only) |

### Socket.IO events

| Event (client → server) | What happens |
|---|---|
| `connect` / `disconnect` | Join the user's private room, set online/offline and last seen, notify others |
| `send_message` | Save the message; deliver to the recipient, or to each group member only; respects blocks and membership |
| `typing_status` | Forward "is typing" to the other person |
| `call_request`, `signaling_signal`, `call_ended` | WebRTC call invitation, offer/answer/ICE relay, hang-up |

| Event (server → client) | Meaning |
|---|---|
| `receive_message` | A new message arrived |
| `message_blocked` | Message not sent (blocked, or not a group member) |
| `user_status_change` | A contact went online or offline |
| `display_typing` | Someone started or stopped typing |
| `incoming_call`, `receive_signaling`, `remote_call_ended` | WebRTC call flow |

### Database tables (`schema.sql`)

| Table | Holds |
|---|---|
| `users` | Username, password hash, name, phone, theme, online flag, last seen |
| `contacts` | Who saved whom, plus blocked and muted flags per contact |
| `messages` | Text or media URL, sender, receiver **or** group, type, status, time |
| `chat_groups` | Group name and creator |
| `group_members` | Which users are in which group |

## What to fix

Bugs and weak spots found by reviewing the code, most important first:

1. **Times are 5 hours off after a reload.** The server and database store UTC, but the browser reads the times as local time. Send ISO timestamps with `Z` and format them in the browser.
2. **Uploads disappear on restart.** Files are saved to `static/uploads/`, which Render wipes on every restart or redeploy. Move them to object storage (Supabase Storage, Cloudinary or S3). There's also no upload size limit yet (`MAX_CONTENT_LENGTH`).
3. **PDFs show as broken images.** Uploads accept PDFs, but every upload is rendered as an `<img>`. Show PDFs as a file card with a download link.
4. **WebRTC calls fail on the receiving side,** and only STUN servers are configured, so calls between different networks often can't connect. Fix the offer/answer timing and add a TURN server. Replace the `confirm()` popup with a ringing screen.
5. **"Delivered" status never happens.** Messages go straight from sent to read. Mark them delivered when the recipient's socket receives them.
6. **Typing indicator doesn't show.** The events are wired up, so the remaining bug is in how the UI matches the sender to the open chat.
7. **`chat.js` calls `/api/current_user` and `/api/contacts`, which don't exist,** so every page load logs two 404 errors. Add the routes or remove the calls.
8. **`last_seen` changes on any update to the user row** (for example, switching themes), because of `ON UPDATE CURRENT_TIMESTAMP` in `schema.sql`. Only the disconnect handler should set it.
9. **Adding a contact by an unregistered phone number creates a placeholder account.** That blocks the real person from registering with their own number later. Replace it with an invite or "claim this number" flow.
10. **Anyone can send a 1-on-1 message to any user ID,** even if they aren't contacts. Decide on WhatsApp-style rules: allow strangers, but show "unknown number" with Block / Add buttons.
11. **Adding or kicking group members asks for a numeric user ID** in a browser prompt. Replace it with a member list.
12. **The GIPHY API key is hard-coded in `chat-media.js`.** Move GIF search behind a small server route so the key stays in an environment variable.
13. **A new database connection is opened for every request and event,** which is slow with TLS. Add a connection pool.
14. **No CSRF tokens on POST routes** (the `SameSite=Lax` cookie only partly covers this), and **no automated tests or CI**.

## Roadmap (WhatsApp-style features to add)

**Messaging**
- Reply to (quote) a message, edit, and "delete for everyone"
- Emoji reactions on messages
- Forward messages and star (save) them
- Search inside a chat and across all chats
- Voice messages recorded in the browser
- Link previews with title and image
- Disappearing messages

**Chats**
- Pin, archive and mute chats; "mark as unread"; "mark all as read"
- Live unread counters in the chat list
- Chat wallpaper per conversation

**Groups**
- Group info page: name, photo, description, member list
- Admin roles (more than just the creator), "leave group"
- @mentions and invite links
- Read receipts per member ("Read by 3")

**Profile and privacy**
- Profile photo and "About" text
- Privacy settings: who sees last seen, profile photo and read receipts
- Status (24-hour stories)
- App lock with a PIN

**Calls**
- TURN server for reliable calls across networks
- Group voice and video calls
- Call history list

**Notifications and devices**
- Web Push notifications when the tab is closed, and an installable PWA
- Multi-device sync
- Mobile client (Android/iOS)

**Security and scale**
- End-to-end encryption (Signal protocol)
- Phone verification with a one-time code, and two-factor login
- Rate limiting on login and messaging
- Redis message queue so Socket.IO can run on several workers
- Automated tests and a CI pipeline

## Deployment

```text
Browser ──► Render (Flask + Socket.IO, one gunicorn worker) ──► TiDB Cloud (MySQL-compatible, TLS)
```

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn -w 1 --threads 100 --bind 0.0.0.0:$PORT app:app` |

The app runs a single worker on purpose: Socket.IO keeps track of connected users in memory, so more than one worker would split users across processes and break live messages. Threads handle the concurrent connections instead.

Environment variables:

| Variable | Example |
|---|---|
| `SECRET_KEY` | a long random string |
| `DB_HOST` | `gateway01.us-east-1.prod.aws.tidbcloud.com` |
| `DB_PORT` | `4000` |
| `DB_USER` | `<prefix>.root` |
| `DB_PASSWORD` | your database password |
| `DB_NAME` | `messenger` |
| `DB_SSL` | `true` (TiDB Cloud only accepts encrypted connections) |

Run `schema.sql` once against the database to create the `messenger` database and its tables.

## Run locally

```bash
git clone https://github.com/Mai11022002/Janus.git
cd Janus
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your own MySQL credentials (keep `DB_SSL=false` for a local MySQL server), then run `schema.sql` against your local MySQL database (MySQL Workbench works fine). Start the app with:

```bash
python app.py
```

## License

MIT, see [LICENSE](LICENSE).
