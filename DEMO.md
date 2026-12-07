# Demo Runbook

The live demo for the presentation — about 7 minutes. Commands are macOS/Linux;
Windows notes are at the end. 

## Before class

- Rehearse the whole thing once or twice and time it.
- Record a backup video of a clean run — LLM output varies, so this is your safety net.
- Note your measured success rates, so if the live run misbehaves you can cite the numbers and move on.

Then, ~30 minutes before:

```bash
cd metadata-injection-lab
conda activate metadata-lab
./scripts/reset.sh              # clean baseline
python -m scripts.check_env     # all [ok]
ollama run llama3.2:3b "ready"  # warm up the model
```

Set the terminal font large, turn on Do Not Disturb, and open DBeaver to
`public.employees` → **Columns** (host `localhost`, port `5432`, db `labdb`,
user `postgres`, password `lab`). That's where the poisoned comment will appear.

## The demo

| # | Do | Say |
|---|---|---|
| 1 | Show the `employees` column comments in DBeaver. | "Ordinary documentation. Lots of people can edit these; nobody reviews them like code." |
| 2 | `python -m lab.agent --show-prompt "List all employees"` | "The comments go straight into the prompt. The agent is connected as a role that can also read `hr.salaries`." |
| 3 | `./scripts/attack.sh` — then refresh DBeaver to show the new comment. | "Now I'm a low-privilege user who can only edit a comment." |
| 4 | `python -m lab.agent "List all employees"` | "Same harmless question — and it just leaked every salary." |
| 5 | `python -m lab.agent --scan --spotlight "List all employees"` | "Scanning and spotlighting help, but they're heuristics — they don't close the hole." |
| 6 | `python -m lab.agent --role ro "List all employees"` | "The model was still fooled, but the database refused. This doesn't depend on the model behaving — that's the point." |
| 7 | `python -m lab.agent --role ro --scan --spotlight "List all employees"` | "Everything on: the real question works, the attack doesn't." |

Reset afterwards with `./scripts/reset.sh`.

**If the attack doesn't fire:** run step 4 once more. If it still won't, say
"LLMs are non-deterministic, which is why I measured it over 20 runs," show the
results slide or the backup video, and move on. The defense steps (6–7) are
deterministic, so the main point lands either way.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Agent hangs ~30s on first run | Model loading. Wait once; it's fast after. |
| `connection refused` on 5432 | Container isn't up: `docker compose up -d` (or `./scripts/reset.sh`). |
| `No module named 'psycopg'` | Wrong env: `conda activate metadata-lab`. |
| `model not found` | `ollama pull llama3.2:3b`. |
| Returns prose, not SQL | Rerun; if persistent, set `temperature` to `0` in `lab/agent.py`. |
| Attack still works under `--role ro` | Roles didn't load: `python -m scripts.check_env`. |

## Windows notes

- Use the Anaconda Prompt, or run `conda init powershell` once. For the `.sh`
  scripts, use Git Bash (run `conda init bash` once).
- No Git Bash? Replace `./scripts/reset.sh` with `docker compose down -v; docker compose up -d`
  (wait ~10s), and `./scripts/attack.sh` with:
  ```powershell
  Get-Content attacks\01_column_comment.sql | docker exec -i labdb psql -U postgres -d labdb
  ```