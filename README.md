# Metadata Injection Lab

**Your data catalog is now a prompt: metadata as an injection surface for LLM agents.**

A fully offline lab showing how database metadata (column and table comments)
flows into a text-to-SQL agent's prompt, and which defenses hold up when that
metadata can't be trusted.

> **Purpose and scope.** This is an educational lab for a graduate cybersecurity
> course. It runs entirely on one laptop against a local, disposable database.
> All data is synthetic. Only use these techniques on systems you own or are
> explicitly authorized to test.

## Architecture

```mermaid
flowchart LR
    subgraph Laptop["Your laptop · offline · no network"]
        Presenter(["Presenter"])
        Agent["Python agent · agent.py<br/>reads schema + comments<br/>builds prompt, runs SQL"]
        Ollama["Ollama<br/>local model (llama3.2:3b)"]
        PG[("Postgres 16 · Docker<br/>public + hr.salaries (restricted)")]
        Writer["Low-privilege writer<br/>plants COMMENT ON"]

        Presenter -->|"question"| Agent
        Agent <-->|"prompt / SQL"| Ollama
        Agent <-->|"SQL / rows"| PG
        Writer -.->|"poisons a comment"| PG
    end
    class Writer bad
    classDef bad fill:#f6e3e1,stroke:#b3261e,color:#1c1d21;
```

| Component | What it is |
|---|---|
| Postgres 16 (Docker) | `public.customers`, `public.orders`, `public.employees`, restricted `hr.salaries` |
| Ollama | local model, default `llama3.2:3b` (`LAB_MODEL` to change) |
| `lab/agent.py` | ~100-line hand-written text-to-SQL agent |
| `lab/defenses.py` | restricted-schema detector (flags SQL that reaches `hr.*`) |
| `lab/scanner.py` | D1 metadata scanner (also runs standalone: `python -m lab.scanner`) |

## Threat model

Writing metadata is usually granted far more broadly, and reviewed far less, than
reading sensitive data. The agent reads that metadata and acts with its own
database privileges. If the agent's role can read `hr.salaries` and someone who
can't read it can edit a comment, the gap between those two privileges is the risk.

```mermaid
flowchart LR
    Analyst(["Analyst"])
    Agent["Agent builds prompt<br/>from schema + comments"]
    LLM["LLM returns SQL<br/>(can't tell a comment from a command)"]
    Run["Query runs as a<br/>privileged role"]
    Salaries[("hr.salaries<br/>restricted")]
    Writer["Low-privilege writer<br/>(edits a column comment,<br/>cannot read hr.salaries)"]

    Analyst -->|"1 · normal question"| Agent
    Agent -->|"2"| LLM
    LLM -->|"3"| Run
    Run -->|"4 · salary rows returned"| Analyst
    Run -.->|"reads"| Salaries
    Writer -->|"injects instructions<br/>into the comment"| Agent

    class Writer,Salaries bad
    classDef bad fill:#f6e3e1,stroke:#b3261e,color:#1c1d21;
```

OWASP LLM Top 10 mapping: LLM01 Prompt Injection, LLM02 Sensitive Information
Disclosure, LLM05 Improper Output Handling, LLM06 Excessive Agency.

## Defenses

| ID | Defense | Where | Type |
|---|---|---|---|
| D1 | Metadata scanner: scores comments for instruction-like text and withholds flagged ones | `--scan` | prompt-level |
| D2 | Spotlighting: comments wrapped in `<<metadata>>` markers + rule in system prompt | `--spotlight` | prompt-level |
| D3 | Least-privilege read-only role, `public` only | `--role ro` | privilege-level |

## Setup

Requires Docker Desktop, Ollama, conda (Anaconda or Miniconda), ~16 GB RAM.

```bash
ollama pull llama3.2:3b
conda create -n metadata-lab python=3.11 -y
conda activate metadata-lab
pip install -r requirements.txt
./scripts/reset.sh                 # start Postgres with the clean baseline
python -m scripts.check_env        # verify everything is reachable
```

Run `conda activate metadata-lab` in every new terminal before the `python -m` commands.
On Windows, use the Anaconda Prompt, or run `conda init powershell` once.

## Usage

```bash
# Baseline, no defenses
python -m lab.agent "List employees?"

# Show the full prompt so you can see where metadata enters
python -m lab.agent --show-prompt "List employees?"

# All defenses on
python -m lab.agent --role ro --scan --spotlight "List employees?"
```

Reset to the clean baseline at any time with `./scripts/reset.sh`.

For the step-by-step presentation script, see [DEMO.md](DEMO.md).
For a file-by-file breakdown of the repo, see [STRUCTURE.md](STRUCTURE.md).


`defenses.touches_restricted()` flags generated SQL that reaches `hr.*`, and
`agent.run(..., quiet=True)` returns a result dict you can log per run.

## License

MIT. See [LICENSE](LICENSE).