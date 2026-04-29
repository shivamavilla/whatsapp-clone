# Django Real-Time Chat Application (WebSocket)

A real-time chat web application built using **Django**, **Django Channels**, **ASGI**, and **WebSocket**.
The project allows multiple users to join a chat room and send/receive messages instantly without refreshing the page.

This project demonstrates how a traditional request-response Django website can be extended into a **live communication system** similar to WhatsApp or Instagram messaging.

---

## 🚀 Features

* User Signup & Login Authentication
* Real-time messaging (instant message delivery)
* Multiple users in a single chat room
* No page refresh required
* Persistent WebSocket connection
* Cloudflare tunnel support for public demo
* Session-based user authentication
* Clean chat UI

---

## 🧠 Technologies Used

| Technology          | Purpose                             |
| ------------------- | ----------------------------------- |
| Django              | Backend web framework               |
| Django Channels     | Adds real-time capability to Django |
| ASGI (Daphne)       | Handles asynchronous connections    |
| WebSocket           | Two-way live communication          |
| HTML/CSS/JavaScript | Frontend UI                         |
| SQLite              | Database (users & sessions)         |
| Cloudflare Tunnel   | Public access for demo              |

---

## 🏗️ Project Architecture

Normal Django works on **HTTP request → response** cycle.

This project extends Django to support **persistent real-time communication** using WebSockets.

```
Browser
   ↕ (WebSocket)
ASGI Server (Daphne)
   ↓
Routing
   ↓
Consumer (Chat Logic)
   ↓
Channel Layer (In-Memory)
   ↓
Other Connected Users
```

---

## 📂 Important Files

| File         | Role                                  |
| ------------ | ------------------------------------- |
| manage.py    | Django command controller             |
| settings.py  | Project configuration                 |
| urls.py      | Handles HTTP routes (login, pages)    |
| asgi.py      | Entry point for WebSocket connections |
| routing.py   | Maps WebSocket URLs to consumers      |
| consumers.py | Handles real-time chat messaging      |
| templates/   | HTML pages                            |
| static/      | CSS and JavaScript files              |
| db.sqlite3   | Database storing users and sessions   |

---

## ⚙️ How It Works (Flow)

1. User opens the website.
2. Django serves HTML using HTTP.
3. JavaScript creates a WebSocket connection.
4. The server upgrades HTTP → WebSocket.
5. User joins a chat room.
6. When a user sends a message:

   * Server receives it in `consumers.py`
   * Message is broadcast to all connected users
7. Other users receive it instantly.

---

## 🔌 Why WebSocket?

HTTP can only respond **after a request**.

Chat applications require:

> Server sending data without being asked.

WebSocket provides:

* Persistent connection
* Two-way communication
* Instant updates

---

## 🧪 Local Setup Instructions

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd <project-folder>
```

### 2. Create virtual environment

```bash
python -m venv venv
source venv/bin/activate      # Mac/Linux
venv\Scripts\activate         # Windows
```

### 3. Install dependencies

```bash
pip install django channels daphne
```

### 4. Apply migrations

```bash
cd whatsapp
python manage.py makemigrations
python manage.py migrate
```

### 5. Create superuser (optional)

```bash
python manage.py createsuperuser
```

### 6. Run the ASGI server

```bash
daphne whatsapp.asgi:application
```

Open:

```
http://127.0.0.1:8000
```

Tip: if you prefer the built-in dev server, `python manage.py runserver` also works for local development.

---

## 🌍 Public Demo using Cloudflare (Optional)

Install Cloudflare tunnel:

```bash
brew install cloudflared
```

Start tunnel:

```bash
cloudflared tunnel --url http://127.0.0.1:8000
```

You will receive a public link:

```
https://random-name.trycloudflare.com
```

Share this link to allow others to join the chat.

---

## ⚠️ Important Settings

In `settings.py`:

```python
ALLOWED_HOSTS = ['*']

CSRF_TRUSTED_ORIGINS = [
    "https://*.trycloudflare.com"
]
```

---

## 💬 WebSocket Endpoint

```
ws://127.0.0.1:8000/ws/chat/general/
```

(Dynamically switches to **wss://** when using HTTPS)

---

## 📌 Limitations

* Uses **In-Memory Channel Layer** (no Redis)
* Messages are lost when server restarts
* Single-server only (not scalable for production)

---

## 🔮 Future Improvements

* Redis channel layer
* Message database storage
* Online/offline user indicator
* Typing indicator
* Private chats
* Message notifications

---

## 🎯 Learning Outcomes

Through this project, I learned:

* Difference between HTTP and WebSocket
* ASGI vs WSGI
* Real-time communication in web apps
* Session authentication with WebSocket
* Broadcasting messages to multiple clients

---

## 👨‍💻 Author

**Shiva**
Student | Backend & Django Learner

---

## 📜 License

This project is created for educational purposes.
