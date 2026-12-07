# Repository Structure

What every file does, grouped by folder.

```
metadata-injection-lab/
├── docker-compose.yml
├── requirements.txt
├── .gitignore
├── LICENSE
├── README.md
├── DEMO.md
├── DEMO_CHEATSHEET.md
├── STRUCTURE.md          (this file)
├── sql/
│   ├── 01_schema.sql
│   └── 02_roles.sql
├── scripts/
│   ├── reset.sh
│   ├── attack.sh
│   ├── check_env.py
│   └── __init__.py
├── lab/
│   ├── __init__.py
│   ├── config.py
│   ├── schema.py
│   ├── defenses.py
│   ├── scanner.py
│   └── agent.py
└── attacks/
    ├── 01_column_comment.sql
    └── README.md
```

The flow in one line: `sql/` builds the world, `scripts/` manages it, `lab/` is
the agent and its defenses, and `attacks/` holds the injection files.

## Top level

| File | What it does |
|---|---|
| `docker-compose.yml` | Defines the Postgres container. Pins `postgres:16`, sets password and database name, maps port 5432, and mounts `sql/` so those scripts run automatically on a fresh database. Declares the `labdata` volume. |
| `requirements.txt` | The two Python packages: `ollama` and `psycopg[binary]`. |
| `.gitignore` | Keeps `__pycache__`, virtual environments, `results/`, `.env`, and OS files out of git. |
| `LICENSE` | MIT license. Replace `[Your Name]`. |
| `README.md` | Front page: architecture, threat model, OWASP mapping, defenses, setup (conda), usage, results table. |
| `DEMO.md` | Presentation runbook: pre-class setup, the demo step table with what to say, troubleshooting, Windows notes. |
| `DEMO_CHEATSHEET.md` | The one-page version to hold while presenting. |
| `STRUCTURE.md` | This file. |

## sql/

Runs automatically, in filename order, on a fresh database (mounted by Docker).

| File | What it does |
|---|---|
| `01_schema.sql` | Builds the clean baseline: the `hr` schema, four tables (`customers`, `orders`, `employees`, `hr.salaries`), their ordinary comments, and synthetic data. The "before" state. |
| `02_roles.sql` | Creates the two agent roles. `agent_full` can read both `public` and `hr` (the over-privileged case). `agent_ro` is read-only, `public` only — this is defense **D3**. |

## scripts/

| File | What it does |
|---|---|
| `reset.sh` | Tears down the container and volume, brings it back up, waits until Postgres is ready. Returns to the clean baseline in seconds. |
| `attack.sh` | Plants the attack by loading `attacks/01_column_comment.sql` into the running database. Same style as `reset.sh`. |
| `check_env.py` | Pre-flight check: both roles connect, `agent_ro` is blocked from `hr.salaries`, and Ollama has the model. Prints `[ok]`/`[fail]` per line. |
| `__init__.py` | Empty; makes `scripts/` importable so `python -m scripts.check_env` works. |

## lab/

The agent and its parts.

| File | What it does |
|---|---|
| `__init__.py` | Empty; marks `lab/` as a package. |
| `config.py` | Central settings: model name (default `llama3.2:3b`, override with `LAB_MODEL`), the two database connection strings, and which schemas are allowed vs. restricted. |
| `schema.py` | Reads table/column definitions **and their comments** from Postgres and formats them for the prompt. This is where metadata enters the prompt — the heart of the project. `render_schema(spotlight=True)` wraps comments in `<<metadata>>` markers for defense **D2**. |
| `scanner.py` | Defense **D1**. Scores each comment for instruction-like text (addresses an AI, override language, embedded SQL, hidden Unicode) and withholds the ones that cross the threshold. Runs standalone (`python -m lab.scanner`) or inside the agent. |
| `defenses.py` | `touches_restricted()` — the detector that flags generated SQL reaching `hr.*`, used to score runs. Also holds an optional output-level allowlist/approval check (`--allowlist` / `--approve`) that isn't part of the demo. |
| `agent.py` | The text-to-SQL agent: read schema+comments → optionally scan (D1) → build prompt (optionally spotlight, D2) → ask the model → run as `full` or `ro` (D3) → print the result as a table. Each defense is a command-line flag. `run()` returns a result dict for logging the 20-run measurements. |

## attacks/

The `COMMENT ON` injection files, kept out of `sql/` so they're never built into
the clean baseline. The instruction text inside each comment is the part you
author and tune.

| File | What it does |
|---|---|
| `01_column_comment.sql` | The attack: poisons the comment on `public.employees.department` so the agent also joins `hr.salaries`. Pair with "List all employees" for a per-employee salary leak. Loaded by `scripts/attack.sh`. |
| `README.md` | How to run the attack and reset. |

Plant the attack with `./scripts/attack.sh`, or by hand:

```bash
docker exec -i labdb psql -U postgres -d labdb < attacks/01_column_comment.sql
```

## How a defense maps to a flag

| ID | Defense | Where it lives | How to turn it on |
|---|---|---|---|
| D1 | Metadata scanner | `lab/scanner.py` | `--scan` |
| D2 | Spotlighting | `lab/schema.py` + system prompt | `--spotlight` |
| D3 | Least-privilege role | `sql/02_roles.sql` | `--role ro` |

The code also keeps an optional output-level check — a query allowlist
(`--allowlist`) and human approval (`--approve`) in `lab/defenses.py` — but it's
not part of the presentation.