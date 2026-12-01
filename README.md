# Janus

A full-stack, real-time messenger app, 1-on-1 and group chat, file sharing, presence, and WebRTC calling, built from scratch with Python and vanilla JavaScript.

🔗 **Live demo:** https://janus-9vfj.onrender.com

> Hosted on Render's free tier with a TiDB Cloud database. The first load after it's been idle can take up to a minute while the server wakes up.

> Still under active development (started May 2026). Core messaging works; a few features below are explicitly in progress — see Known Issues.

## Features

- User registration and login, with hashed passwords
- Real-time 1-on-1 messaging over WebSockets (no page reloads)
- Group chat: create groups, add/remove members
- Contact management: add, delete, block, mute
- Photo and PDF sharing in chats
- Message status tracking (sent / delivered / read)
- Online/offline presence, with last-seen timestamps
- Light and dark mode
- WebRTC audio/video calling (see Known Issues)

## Stack

- **Backend:** Python, Flask, Flask-SocketIO (WebSockets), MySQL
- **Frontend:** Vanilla JavaScript, Jinja2 templates, custom CSS — no framework
- **Real-time:** Socket.IO for messaging/presence, WebRTC for calls
- **Hosted on Render** (Flask app with Socket.IO) with a **TiDB Cloud** database (MySQL-compatible)

## Known issues / actively being worked on

- WebRTC calling works from the caller's side; the receiver's side isn't fully working yet
- "User is typing..." indicator isn't working yet
- Real-time presence system is implemented but may have edge-case bugs
- Uploaded photos and PDFs are stored on the server's disk, which Render clears on every restart, so older attachments disappear

## Roadmap

- Starred/pinned messages, "select chats," "mark all as read," app lock
- End-to-end message encryption
- Multi-factor authentication
- Mobile (Android/iOS) client
- Horizontal scaling for concurrent users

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
