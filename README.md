```
EZCTF/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI application and API routes
│   │   ├── database.py             # SQLite connection and initialization
│   │   │
│   │   ├── engine/
│   │   │   ├── __init__.py
│   │   │   ├── context.py          # Execution context passed to modules
│   │   │   ├── scheduler.py        # Task scheduling and concurrency
│   │   │   ├── executor.py         # Module execution
│   │   │   └── events.py           # Event creation and dispatch
│   │   │
│   │   ├── modules/
│   │   │   ├── __init__.py
│   │   │   ├── base.py             # Module interface and execution context
│   │   │   ├── registry.py         # Available module registration
│   │   │   └── examples/
│   │   │       ├── __init__.py
│   │   │       └── ping.py
│   │   │
│   │   └── models/
│   │       ├── __init__.py
│   │       ├── task.py             # Task state and metadata
│   │       ├── event.py            # Event data
│   │       └── workflow.py         # Workflow configuration
│   │
│   ├── requirements.txt
│   └── pyproject.toml
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   │   ├── Workflows.tsx
│   │   │   └── Execution.tsx
│   │   ├── api/
│   │   │   └── client.ts           # Backend API communication
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts
│
├── data/
│   └── .gitkeep                    # SQLite database and execution artifacts
│
├── .gitignore
└── README.md
```

```
cd ~/EZCTF/backend; uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```