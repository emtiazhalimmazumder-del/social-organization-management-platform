# Social Organization Management Platform (SOMP)

A web platform for a social organization in Bangladesh. Members can donate blood, find disaster shelters, send emergency alerts, support donation campaigns, share food and essentials, learn, volunteer, plant trees, learn about early marriage, and ask an AI assistant about the organization.

Built by **Group 11** for CSE471.

| Member | Module 1 | Module 2 | Module 3 |
|---|---|---|---|
| MD. Tamejul Habib | Blood donation | Donation campaigns | Learning hub, Volunteering |
| Emtiaz Halim Mazumder | Disaster shelters | Essentials drive | Income projects, Tree plantation |
| Shafi Ahmed Khan Rafi | Emergency SOS | Food rescue | Early marriage awareness, Assistant chatbot |

## Features

**Module 1**
- **Blood donation:** donor registration, blood requests, search by group and district, e-mail to suitable donors.
- **Disaster shelters:** shelters on a map, assistance requests, weather and preparedness alerts.
- **Emergency SOS:** alerts with location, e-mail to volunteers, responders and status updates.

**Module 2**
- **Donation campaigns:** campaigns with goals and deadlines, donations confirmed by an admin, receipts, progress bars, CSV reports.
- **Essentials drive:** collection points, stock records, donation pledges, help requests and distribution.
- **Food rescue:** restaurants report leftover food, volunteers reserve and deliver it, impact numbers.

**Module 3**
- **Learning hub:** study materials, seminars and competitions, AI-made quizzes with explanations and learning tips (Gemini).
- **Volunteering:** events, volunteer hours, group chats and AI-suggested activities (Groq).
- **Income projects:** handicraft and skill projects with products, sales, expenses and profit reports.
- **Tree plantation:** campaigns, planted trees with photos and check-ups, AI species identification from the photo (Gemini).
- **Early marriage awareness:** articles, a support directory, personalized suggestions and help finder (Groq).
- **Assistant:** a chatbot that answers about the organization, events, donations and volunteering and links to the right page (Gemini).

Accounts, login, password reset, profile and a dashboard are shared by every feature.

## Technology

| Part | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL 16 (Docker), SQLAlchemy 2, Alembic migrations |
| Validation and login | Pydantic, JWT tokens, scrypt password hashing |
| Frontend | HTML, plain JavaScript, Tailwind CSS 3 |
| Images | Pillow |
| Free outside services | Resend (e-mail), Google Maps, WeatherAPI, Google Gemini, Groq |

No paid service is needed.

## Folder layout

```
backend/
  app/
    main.py            starts the app and finds every feature
    core/              settings, database, login, e-mail, AI, uploads, rate limits
    routers/           accounts, users, site (menu, dashboard), AI test
    features/<name>/   one folder per feature: models, schemas, service, router, seed
  alembic/versions/    database migrations (0001 to 0013)
frontend/
  src/input.css        Tailwind source
  public/              pages, scripts and built CSS
    features/<name>/   the pages of each feature
docker-compose.yml     the database
.env.example           the settings you must fill in
```

A feature is a folder in `backend/app/features/`. The app finds it by itself, so adding a feature needs no change in shared code.

## Setup

You need Python 3.12 or newer, Node.js and Docker.

1. Copy `.env.example` to `.env` and fill it in (see **Settings** below).
2. Start the database from the project folder:
   ```
   docker compose up -d
   ```
3. Create the Python environment and install packages:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r backend\requirements.txt
   ```
4. Create the tables and the first data (inside `backend`):
   ```
   cd backend
   alembic upgrade head
   python -m app.seed --demo
   ```
   `--demo` adds sample members and sample data for every feature. Leave it out to create only the admin account.
5. Build the styles (inside `frontend`):
   ```
   cd ..\frontend
   npm install
   npm.cmd run build
   ```
6. Run the website (inside `backend`):
   ```
   ..\.venv\Scripts\uvicorn app.main:app --reload
   ```
   Open http://localhost:8000. The API documentation is at http://localhost:8000/docs.

After pulling new code, run `pip install -r backend\requirements.txt`, `alembic upgrade head` and `npm.cmd run build` again.

## Logins (demo data)

| Account | E-mail | Password |
|---|---|---|
| Admin | `ADMIN_EMAIL` from `.env` | `ADMIN_PASSWORD` from `.env` |
| Volunteer | rahim@example.com | demo12345 |
| Member | nusrat@example.com | demo12345 |

## Settings (`.env`)

Never push `.env` to GitHub. It is already ignored.

| Setting | Purpose |
|---|---|
| `POSTGRES_*`, `DATABASE_URL` | Database. `DATABASE_URL` overrides the others (for example an online database). |
| `SECRET_KEY` | Any long random text. Signs login tokens. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | The first admin account. |
| `APP_URL` | Address of the website, used in e-mail links. |
| `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TEST_RECIPIENT` | E-mail. Without your own domain, Resend only delivers to your own account, so set `EMAIL_TEST_RECIPIENT`. |
| `GOOGLE_MAPS_API_KEY`, `GOOGLE_MAPS_MAP_ID` | Maps. |
| `WEATHER_API_KEY` | Weather alerts. |
| `GEMINI_API_KEY` | Quizzes, tree photo check and the assistant. Free key: https://aistudio.google.com/apikey |
| `GROQ_API_KEY` | Volunteer suggestions and awareness content. Free key: https://console.groq.com/keys |
| `GEMINI_MODEL`, `GEMINI_API_STYLE`, `GROQ_MODEL` | Optional. Change the model if one is retired or not available to your key. |

Every service is optional. Without a key, the matching part shows a clear message or uses a simple built-in alternative, and the rest of the site works.

To check the AI keys: log in as admin, open **Members**, and press **AI services > Test connections**.

## Things to know

- **AI and privacy:** questions to the AI are sent to Google or Groq and are not stored by this project. People are told not to type private details. Free plans have daily limits.
- **Helpline numbers:** the awareness directory ships with public helpline numbers marked "not yet checked". An admin must verify each one before the site is shown to real users.
- **Assistant knowledge:** the chatbot's starter entries are samples. Edit them on the assistant's Manage page and replace the contact details.
- **Photos:** tree photos are saved in `uploads/` (ignored by git) with unguessable names, after being checked and stripped of hidden location data.

## Database migrations

```
alembic upgrade head                                  apply all migrations
alembic revision --autogenerate -m "what changed"     create a new one after changing a model
```
