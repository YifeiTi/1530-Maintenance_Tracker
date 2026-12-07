# 1530_Maintenance_Tracker

Members: Yifei Tian, Bakhtiyor Alimov, Dylan Do, Edward Cho, Akshay Ramkumar

## Project Description

- Maintenance Tracker is a web application that helps tenants and landlords manage apartment maintenance issues in one shared place. Today, many maintenance problems go unreported because each roommate assumes someone else already told the landlord, and the ones that do get reported are scattered across text messages with no clear record of who reported what, when, or what happened next.

- With Maintenance Tracker, a tenant logs into an account linked to their unit and submits a report with a short description and an optional photo. Every tenant in the unit can see all active reports, which prevents duplicate messages and makes sure everyone knows an issue has already been raised. Each report is dated on submission and carries a status, so tenants can follow its progress. The landlord can review incoming reports, update their status as action is taken, and mark them resolved.

## Tech Stack

| Layer                   | Technology           | Justification                                                                                                                         |
| ----------------------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Language(s)             | Python, JavaScript   | Python will be used for backend functionality while JavaScript will be used for the UI                                                |
| Frontend                | Next.js, React       | Next.js allows us to create reusable components which will be nice if we want to make a different dashboard for tenants and landlords |
| Backend                 | Python               | Our team has most experience using python.                                                                                            |
| Database                | PostgreSQL, Supabase | We want to host our database so our team can access and see data without having to configure a separate database.                     |
| APIs / External Service | FastAPI              | FastAPI will allow us to practice making endpoints and will be easy to divide up services for team members.                           |

## Prerequisites

- Python 3.12.4 (tested)
- Node.js v26.10.0 (tested)
- npm 11.19.1 (tested)
- Access to the team's Supabase project
- Git

## Setup and Run

### 1. Clone

```bash
git clone https://github.com/YifeiTi/1530-Maintenance_Tracker.git
cd 1530-Maintenance_Tracker
```

### 2. Environment Variables

The backend connects to the team's Supabase PostgreSQL database through the DATABASE_URL environment variable. Copy backend/.env.example to backend/.env and replace [YOUR-PASSWORD] with the database password (ask a teammate, or reset it in Supabase under Project Settings, Database). Never commit .env; it is gitignored.

If the direct connection fails on your network, copy the full Session pooler connection string instead (Supabase: Connect > Session pooler). Direct connections normally require IPv6; the session pooler supports IPv4. The pooler's hostname and username differ from the direct connection, so do not just replace the host. See the [Supabase connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres).

URL-encode special characters in the password (for example, `@` becomes `%40`). The backend always loads `backend/.env`, regardless of the working directory, and an existing `DATABASE_URL` environment variable takes precedence. Restart the backend after changing its configuration. PostgreSQL connections default to `sslmode=require` and a five-second connection timeout.

### 3. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate      # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 4. Frontend

```bash
cd frontend
npm ci
npm run dev
```

The frontend forwards `/api/reports` requests to FastAPI at `http://127.0.0.1:8000`. Start the backend and frontend in separate terminals. If the backend runs elsewhere, set `API_BASE_URL` before starting/building Next.js (for example, `API_BASE_URL=http://127.0.0.1:8001 npm run dev`). Do not place database credentials in this variable.

## How to Check That It Works

- Backend: open http://localhost:8000/health and you should see `{"status":"ok"}`.
- Frontend: open http://localhost:3000 and you should see the main page of Maintenance Tracker.
- Database: open http://localhost:8000/health/db. `{"status":"ok"}` means the backend can reach Supabase. If it fails, check that `DATABASE_URL` is set in `backend/.env`. If the direct connection doesn't work, use the session pooler URI from Supabase Connect.

## Team Contributions

| Team member | Contributions |
| --- | --- |
| Yifei Tian | Connected the backend to Supabase and fixed the connection setup. Wrote the landlord update endpoint, the tenant profile form, and the landlord demo controls. |
| Bakhtiyor Alimov | Set up the FastAPI backend with the /health endpoint, built POST /reports, and set up CI. Reviewed backend PRs. |
| Dylan Do | Built GET /reports/{id} so a single report and its status can be viewed. |
| Edward Cho | Built GET /reports for a unit's active reports, kept the README up to date, and cleaned up the Python cache files. |
| Akshay Ramkumar | Set up the Next.js frontend and built the report screens (submit, active list, details) and the frontend tests. |

## GenAI Usage

Generative AI was used by some team members this sprint for coding, debugging, and writing tests. The tool, purpose, and prompts or transcript for each person are listed below.

| Team member | Tool and purpose | Prompts, transcript, or affected files |
| --- | --- | --- |
| Bakhtiyor Alimov | Cursor, to draft POST /reports and the blank-description test. | Write a FastAPI POST /reports endpoint. The body has description and unit_id. Reject a blank description with 400 and the message "Description is required." Insert into maintenance_requests with status Submitted and a server-set submitted_at, and return the new row. Add one pytest that posts a blank description and expects 400, without needing a database connection. |
| Yifei Tian | ChatGPT was used for coding, debugging, and making a good prompt for Codex for issues that needed resolving. | Codex made a patch endpoint so landlords are able to modify entries of reports' statuses. It also helped debug the Supabase connection and test to see if the connection was working. Transcript: https://chatgpt.com/share/6b0116ea-3ae0-83ea-b5ae-83d4c4524022 |
| Akshay Ramkumar | Frontend tests and web layout. | |
| Edward Cho | Assistance with writing tests for GET /reports only. | To get help create a pytest test for the GET /reports endpoint. |

The prompts above are as originally written. Some were written before POST /reports was fixed to match the Supabase schema, so they mention the old status "Submitted" and a submitted_at column. The database now uses the statuses open, in_progress, and resolved, and the timestamp column is created_at.
