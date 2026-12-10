# TaskFlow – Collaborative Project Management Platform

**CodeAlpha Full Stack Development Internship – Task 3: Project Management Tool**
(`CodeAlpha_ProjectManagementTool`)

TaskFlow is a professional, real-time project management platform inspired by
Trello and Asana. Teams create group projects, invite members, plan work on a
Kanban board, assign tasks, discuss them, and get notifications — all updating
live across every connected browser.

Built with **Django + Django REST Framework + JWT (Simple JWT) + Django
Channels (WebSockets)** on the backend and **vanilla HTML/CSS/JS + Fetch API +
HTML5 Drag & Drop** on the frontend.

---

## ✨ Features

| Area | What you get |
| --- | --- |
| **Landing page** | Hero section, feature grid, project overview, collaboration benefits, responsive footer |
| **Authentication** | Register / login (username **or** email) / logout, JWT access + refresh tokens with rotation & blacklisting, profile & avatar management, password change |
| **Dashboard** | Welcome message, stats (total / active / completed projects, pending tasks), my tasks, upcoming deadlines, recently updated projects, recent notifications, quick project creation |
| **Projects** | Create / edit / delete, dates & status, search & filter, progress bars, 3 roles (**Owner / Admin / Member**) with real permission checks |
| **Members** | Invite by username or email, promote/demote, remove (owner protected), join/leave, live membership updates |
| **Kanban boards** | Default columns *To Do → In Progress → Review → Completed*, add/rename/re-map/delete columns, **HTML5 drag & drop**, positions, filters by assignee & priority |
| **Tasks** | Title, rich description, priority (Low/Medium/High/Urgent), status, start & due dates, labels, assignee, position, timestamps, overdue detection, per-role edit/delete permissions |
| **Comments** | Task discussions with edit/delete of own comments, moderator delete, **@mentions** with notifications, live updates |
| **Attachments** | Upload files to tasks (whitelisted types, 5 MB limit), download, delete by uploader or moderator |
| **Notifications** | Task assigned / updated / status changed, comments, mentions, added to project, deadline reminders, unread badge, dropdown, full page, mark read / all read — **pushed live over WebSockets** |
| **Real-time** | Django Channels consumers for board, comments, activity and notifications; JWT-validated sockets; membership-authorized groups; auto-reconnect with backoff |
| **Activity log** | Chronological feed of every project event, live timeline |
| **Admin panel** | Manage users, projects, memberships, boards, tasks, comments, attachments, notifications and activity |
| **UI/UX** | Custom design system, dark sidebar, priority badges, avatars, progress bars, modals, toasts, empty states, loading states, responsive down to 375 px |

---

## 🧰 Tech stack

- **Backend:** Python 3.10+, Django 4.2/5.0, Django REST Framework, Simple JWT, Django Channels 4 + Daphne (ASGI)
- **Real-time:** WebSockets; channel layer = Redis in production, in-memory in development
- **Database:** SQLite (development) / PostgreSQL (production) via Django ORM
- **Frontend:** HTML5, CSS3, vanilla JavaScript, Fetch API, HTML5 Drag & Drop API (no build step)
- **Auth:** JWT (Bearer tokens), Django password hashing

---

## 📁 Project structure

```
CodeAlpha_ProjectManagementTool/
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/            # settings, urls, asgi (WebSocket), wsgi
│   ├── accounts/          # auth endpoints, Profile model
│   ├── projects/          # Project, ProjectMember + APIs
│   ├── boards/            # Kanban columns + APIs
│   ├── tasks/             # Task + CRUD/status/assign APIs
│   ├── comments/          # discussion + mention notifications
│   ├── notifications/     # Notification + check_deadlines command
│   ├── activity/          # Activity feed
│   ├── attachments/       # task files
│   └── api/               # shared permissions/serializers, WebSocket consumers,
│                          #   dashboard endpoints, tests, seed_demo command
├── frontend/              # served by Django (same origin, no CORS issues)
│   ├── index.html … profile.html   (10 pages)
│   ├── css/  style, dashboard, board, responsive
│   └── js/   main, auth, websocket, notifications, dashboard,
│             projects, boards, tasks, comments, activity
├── README.md
└── .gitignore
```

---

## 🚀 Quick start (local development)

Prerequisites: **Python 3.10+** and pip. Redis is *optional* for development.

```bash
# 1. clone / enter the project
cd CodeAlpha_ProjectManagementTool/backend

# 2. create and activate a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

# 3. install dependencies
pip install -r requirements.txt

# 4. create your environment file
cp .env.example .env          # Windows: copy .env.example .env

# 5. apply migrations (creates db.sqlite3 and all tables)
python manage.py migrate

# 6. (recommended) load realistic demo data + an admin account
python manage.py seed_demo

# 7. start the server  (serves BOTH http and WebSockets via Daphne/ASGI)
python manage.py runserver
```

Open **http://127.0.0.1:8000/** — landing page, login, dashboard, boards,
real-time — everything runs from this single command.

### Demo accounts (created by `seed_demo`)

| Username | Password | Role |
| --- | --- | --- |
| `alex` | `Demo@1234` | Owner of “Website Redesign”, “Marketing Campaign Q3” |
| `sarah` | `Demo@1234` | Owner of “Mobile App MVP”, admin on “Website Redesign” |
| `mike` | `Demo@1234` | Member on “Website Redesign” / admin on “Mobile App MVP” |
| `priya` | `Demo@1234` | Member / admin on “Marketing Campaign Q3” |
| `admin` | `Admin@1234` | Django superuser (http://127.0.0.1:8000/admin/) |

You can also create your own superuser at any time:

```bash
python manage.py createsuperuser
```

> `python manage.py seed_demo` is idempotent (skips when demo data exists).
> Use `python manage.py seed_demo --force` to wipe and recreate it.

---

## 🔄 Database migrations & superuser

- `python manage.py makemigrations` – create migration files after model changes
  (one migration per app is already included: `accounts`, `projects`, `boards`,
  `tasks`, `comments`, `notifications`, `activity`, `attachments`)
- `python manage.py migrate` – apply migrations (also creates the JWT token
  blacklist tables used for logout/rotation)
- `python manage.py createsuperuser` – add an admin for `/admin/`

---

## ⚡ Real-time communication (Channels + Redis)

**Development (no Redis needed):** when `REDIS_URL` is empty, TaskFlow uses
Django's in-memory channel layer. `python manage.py runserver` serves ASGI
through Daphne (the `daphne` app is installed), so WebSockets work with a
single process — perfect for demos and the two-browser test.

**Production (Redis):** the channel layer must be shared by all worker
processes.

```bash
# install & run redis (Ubuntu/Debian)
sudo apt install redis-server
sudo systemctl start redis-server

# or with docker
docker run -d --name taskflow-redis -p 6379:6379 redis:7
```

Then set it in `backend/.env`:

```
REDIS_URL=redis://127.0.0.1:6379/1
```

### WebSocket endpoints

| Endpoint | Purpose |
| --- | --- |
| `ws/projects/<project_id>/board/` | live board/task create, update, move, delete, column events |
| `ws/projects/<project_id>/comments/` | live comment created/updated/deleted |
| `ws/projects/<project_id>/activity/` | live activity feed |
| `ws/notifications/` | personal live notifications + unread count |

**Authentication:** pass the JWT access token as a query parameter
(`?token=<access>`), because browsers cannot set custom headers on WebSocket
connections. Every connection is validated (invalid/expired token → close
`4001`), and project sockets additionally check membership (non-member → close
`4003`). Clients auto-reconnect with exponential backoff after refreshing the
token.

Quick browser-side example:

```js
const ws = new WebSocket(`ws://${location.host}/ws/notifications/?token=${accessToken}`);
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

## 🔌 REST API reference

All endpoints are under `/api/` and require `Authorization: Bearer <access>`
except `register`, `login` and `token/refresh`. Lists are paginated
(`?page=1&page_size=10`).

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/api/auth/register/` | create account (returns tokens) |
| POST | `/api/auth/login/` | login with username **or** email |
| POST | `/api/auth/logout/` | blacklist the refresh token |
| POST | `/api/auth/token/refresh/` | rotate tokens |
| GET | `/api/auth/profile/` | current user + profile |
| PATCH | `/api/auth/profile/update/` | update profile/avatar (multipart) |
| POST | `/api/auth/password/change/` | change password |
| GET | `/api/projects/` | list my projects (`?search=`, `?status=`, `?ordering=`) |
| POST | `/api/projects/create/` | create project (+ owner member + 4 default boards) |
| GET/PUT/DELETE | `/api/projects/<id>/`, `/update/`, `/delete/` | detail (member), update (admin+), delete (owner) |
| GET | `/api/projects/<id>/members/` | list members |
| POST | `/api/projects/<id>/members/add/` | add member by username/email + role (admin+) |
| DELETE | `/api/projects/<id>/members/<user_id>/` | remove member / leave project |
| PATCH | `/api/projects/<id>/members/<user_id>/role/` | change role (owner) |
| GET | `/api/projects/<id>/boards/` | list columns |
| POST | `/api/projects/<id>/boards/create/` | add column |
| PUT/DELETE | `/api/boards/<id>/update/`, `/delete/` | edit column / delete (tasks reassigned) |
| GET | `/api/projects/<id>/tasks/` | list tasks (`?search= &assignee= &priority= &status= &board= &overdue= &ordering=`) |
| POST | `/api/tasks/create/` | create task |
| GET | `/api/tasks/<id>/` | task detail (with `can_edit` / `can_delete`) |
| PUT/PATCH | `/api/tasks/<id>/update/` | edit task (role-based) |
| DELETE | `/api/tasks/<id>/delete/` | delete task (creator/admin+) |
| PATCH | `/api/tasks/<id>/status/` | move card (`{status, board, position}`) |
| PATCH | `/api/tasks/<id>/assign/` | assign/unassign (`{assignee}`) |
| GET/POST | `/api/tasks/<id>/comments/` | list / add comments |
| PUT/DELETE | `/api/comments/<id>/` | edit own / delete own (moderators any) |
| GET | `/api/notifications/` | list (`?unread=1`, `?type=`) |
| PUT | `/api/notifications/<id>/read/` | mark one read |
| POST | `/api/notifications/mark-all-read/` | mark all read |
| GET | `/api/notifications/unread-count/` | badge count |
| GET | `/api/projects/<id>/activity/` | activity feed (`?action=`) |
| GET | `/api/dashboard/` | dashboard aggregation |
| GET | `/api/dashboard/my-tasks/` | tasks assigned to me (filters + ordering) |
| GET/POST | `/api/tasks/<id>/attachments/` | list / upload (multipart `file`) |
| DELETE | `/api/attachments/<id>/` | delete (uploader/moderator) |

Status codes follow REST semantics: `200/201/204` success, `400` validation,
`401` unauthenticated, `403` unauthorized (or non-member), `404` missing.

---

## 🗄️ Database models

`Profile`, `Project`, `ProjectMember`, `Board`, `Task`, `Comment`,
`Notification`, `Activity`, `Attachment` — see each app's `models.py`.
Highlights:

- **Project** `owner → User`, `status` (planning/active/on_hold/completed/archived), computed `progress` from completed tasks
- **ProjectMember** unique `(project, user)`, role constraint (`owner/admin/member`)
- **Board** ordered columns with optional `status_key` mapping (column → task status) so drag & drop updates statuses and progress automatically
- **Task** `project`, `board`, `assigned_to`, `created_by`, priority, status, dates, labels, position; indexes on the hot filter paths
- **Comment** with `@mention` parsing; **Notification** typed + unread index; **Activity** per-project feed; **Attachment** with type/size validation

---

## 🧪 Testing

### Automated tests

```bash
python manage.py test api -v 2
```

Covers registration/login, profile, project CRUD, role permissions (member
cannot update/remove, owner protected), default boards, task create/assign/
status/permissions, comment edit/delete rules, mention notifications,
notification privacy + mark-read, dashboard aggregation, and unauthorized
access prevention (401/403/400).

### Manual test checklist (matches the assignment)

| # | Workflow | How |
| --- | --- | --- |
| 1 | Register & log in | `/register/` → `/login/` (demo: `alex` / `Demo@1234`) |
| 2 | Create a project | Dashboard → *New project* (4 default columns are created) |
| 3 | Invite team members | Project → *Members* tab → invite `mike` |
| 4 | Create a project board | Board → *Add column* |
| 5 | Create tasks | Board → *Add task* / *New task* |
| 6 | Assign tasks | Task modal or task-details → Assignee |
| 7 | Change priority / deadlines | Task-details selects |
| 8 | Move tasks between columns | **Drag & drop** cards on the board |
| 9 | Edit / delete tasks | Task-details page |
| 10 | Add / delete comments | Task-details → discussion (try `@mike`) |
| 11 | Receive notifications | Bell dropdown + `/notifications/` page |
| 12 | View project activity | Project → *Activity* tab |
| 13 | Upload attachments | Task-details → *Attach file* |
| 14 | **Real-time with two browsers** | Window A: `alex`, Window B: `mike` — both open the same board; move a card in A → it appears instantly in B; assign a task to `mike` → B gets a toast + badge |
| 15 | Membership permissions | Log in as a user who is **not** a member and open the project URL → 403 |
| 16 | Unauthorized API access | `curl /api/projects/<id>/` without a token → 401 |

### Deadline notifications

```bash
python manage.py check_deadlines          # tasks due within 48 h
python manage.py check_deadlines --days 7 # custom horizon
```

Schedule with cron, e.g. daily at 08:00:
`0 8 * * * cd /path/to/backend && python manage.py check_deadlines`

---

## 🔒 Security

- Django password hashing (PBKDF2) + password validators
- JWT access (60 min) / refresh (7 days) with rotation + blacklisting
- Every project/task/comment/attachment endpoint validates **membership and role**
- All WebSocket connections token-authenticated + membership-checked
- Upload validation (extension whitelist, 5 MB max)
- Secrets and credentials via `.env` (`python-dotenv`), never committed
- CORS restricted to configured origins; correct HTTP status codes everywhere
- SQL safety via ORM; output escaping in the frontend (`TF.escapeHtml`)

---

## 🌍 Deployment guide

1. **Environment:** set in `backend/.env`
   - `DJANGO_SECRET_KEY=<long random string>`
   - `DJANGO_DEBUG=False`
   - `DJANGO_ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com`
   - `REDIS_URL=redis://127.0.0.1:6379/1`
   - `DB_ENGINE=postgres` + `DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT`
   - `CORS_ALLOWED_ORIGINS=https://yourdomain.com`
2. **Database:** `python manage.py migrate` (PostgreSQL: create the DB first,
   `pip install psycopg2-binary` — already in requirements)
3. **Static files:** `python manage.py collectstatic`
4. **ASGI server:** `daphne -b 0.0.0.0 -p 8000 config.asgi:application`
   (or `uvicorn config.asgi:application --workers 4` — uvicorn needs an async
   channel layer like Redis)
5. **Process manager (systemd example):**

   ```ini
   [Unit]
   Description=TaskFlow ASGI
   After=network.target redis.service

   [Service]
   WorkingDirectory=/srv/taskflow/backend
   Environment=DJANGO_SETTINGS_MODULE=config.settings
   ExecStart=/srv/taskflow/venv/bin/daphne -b 127.0.0.1 -p 8000 config.asgi:application
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```

6. **Nginx reverse proxy** (HTTP + WebSocket upgrade):

   ```nginx
   location / {
       proxy_pass http://127.0.0.1:8000;
       proxy_set_header Host $host;
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_http_version 1.1;
       proxy_set_header Upgrade $http_upgrade;      # WebSocket support
       proxy_set_header Connection "upgrade";
   }
   location /static/ { alias /srv/taskflow/backend/staticfiles/; }
   location /media/  { alias /srv/taskflow/backend/media/; }
   ```

7. **Cron:** `python manage.py check_deadlines` once a day.

---

## 🐙 Uploading to GitHub

```bash
cd CodeAlpha_ProjectManagementTool
git init
git add .
git commit -m "TaskFlow – CodeAlpha Task 3: Project Management Tool"
git branch -M main
git remote add origin https://github.com/<your-username>/CodeAlpha_ProjectManagementTool.git
git push -u origin main
```

`.gitignore` already excludes `venv/`, `db.sqlite3`, `media/`, `.env`,
`__pycache__/` and other runtime artifacts — your repository stays clean.
Add screenshots of the dashboard/board to the README for a stronger portfolio.

---

## 🛠️ Troubleshooting

| Problem | Fix |
| --- | --- |
| Port 8000 already in use | `python manage.py runserver 8001` |
| WebSocket connects then closes (`4001`) | Access token expired — the frontend refreshes automatically; for manual tests fetch a fresh token from `/api/auth/login/` |
| WebSocket closes (`4003`) | That user is not a member of the project (expected protection) |
| Real-time works but stops after restart (dev) | In-memory channel layer is per-process — restart both clients, or set `REDIS_URL` |
| `redis.exceptions.ConnectionError` | Redis isn't running (`systemctl start redis-server` / docker) or `REDIS_URL` is wrong |
| `ModuleNotFoundError: django` | Virtual environment not activated, `pip install -r requirements.txt` |
| `ImproperlyConfigured: 'Pillow'` / avatar upload fails | `pip install Pillow` (included in requirements) |
| Media files 404 in production | Serve `MEDIA_ROOT` via nginx, or use a CDN/S3 storage backend |
| 403 on API responses | Token missing/expired, or the user is not a project member (check role) |
| Stale JS/CSS after upgrading | Hard-refresh (Ctrl+F5); asset URLs are versioned (`?v=2`) |

---

## 📄 Notes

- The bundled frontend is served by Django itself (same origin) — open
  <http://127.0.0.1:8000/>. If you prefer serving `frontend/` from another
  port during development, add that origin to `CORS_ALLOWED_ORIGINS` and swap
  the API base in `frontend/js/main.js`.
- Demo data (users/projects/tasks) is for presentation; `seed_demo --force`
  resets it. Delete `db.sqlite3` + `media/` for a completely fresh start.
- Built as the CodeAlpha Full Stack Development Internship Task 3 deliverable.
