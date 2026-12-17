# JobScout

A job-hunting assistant that runs on your own laptop. Each morning it searches public
job sources for the roles you want, scores every posting against your resume, and
drafts tailored resume bullets and a cover letter for the best matches. You review
everything in an inbox. It never applies or sends anything for you.

> **Status: early development.** The project is being built step by step (see
> [Progress](#progress)). Right now only the project setup and configuration exist.

## How it works

Six agents, coordinated with LangGraph:

| Agent | Job |
|---|---|
| Planner | Decides what to search today, based on your config and recent runs |
| Searcher | Collects postings from job APIs and search results, and removes duplicates |
| Matcher | Scores each job 0–100 against your resume and explains the score |
| Writer | Drafts resume bullets and a short cover letter for strong matches |
| Checker | Rejects any draft that claims a skill or fact not on your resume |
| Analyst | Writes and runs pandas code in a locked Docker container to chart market stats |

Design choices:

- **Your resume stays on your machine.** All language-model calls go to local models
  through Ollama (`qwen2.5:7b` and `llama3.2:3b`). Tracing sends metadata only, never
  resume text or drafts.
- **No scraping, no logins.** Jobs come from official APIs (Greenhouse, Lever, Ashby,
  and optionally Adzuna) and from Tavily search results.
- **A human approves everything.** Drafts wait in the inbox until you approve, edit or
  reject them.
- **Generated code is sandboxed.** The analyst's code runs in a container with no
  network, a read-only filesystem, and memory, CPU and time limits.

## Tech stack

Python 3.12 · uv · LangGraph · LiteLLM · Ollama · PostgreSQL 16 + pgvector ·
SQLAlchemy 2 (async) · Alembic · FastAPI · Streamlit · Docker · structlog · Langfuse ·
pytest · ruff · mypy · GitHub Actions

## Getting started

You need [uv](https://docs.astral.sh/uv/), [Docker Desktop](https://www.docker.com/products/docker-desktop/)
and [Ollama](https://ollama.com/).

```bash
git clone https://github.com/ParthaAnil/jobscout.git
cd jobscout
uv sync

ollama pull qwen2.5:7b
ollama pull llama3.2:3b

cp .env.example .env        # then fill in the values
```

In `.env`:

- `JOBSCOUT_API_KEY` and `POSTGRES_PASSWORD`: generate each one with
  `uv run python -c "import secrets; print(secrets.token_urlsafe(32))"`.
- `TAVILY_API_KEY`: from [tavily.com](https://tavily.com) (free tier).
- `LANGFUSE_*`: optional, from [langfuse.com](https://langfuse.com).
- `ADZUNA_*`: optional. Leave them empty and the Adzuna source is skipped.

Then edit `config.yaml` with the job titles, locations and companies you want to track.

Check that the configuration loads:

```bash
uv run python -c "from app.config import get_settings, load_search_config; s = get_settings(); print(load_search_config(s.search_config_path))"
```

## Progress

- [x] Environment: Docker, Ollama and local models
- [ ] Project scaffold: settings, health check, API key auth, Docker Compose, CI *(in progress)*
- [ ] Database schema and migrations (Postgres + pgvector)
- [ ] LLM gateway with typed outputs, retries and caching
- [ ] Resume parsing into a structured profile
- [ ] Job sources and de-duplication
- [ ] Matcher
- [ ] Writer and fact checker
- [ ] Sandboxed analyst
- [ ] Planner and supervisor
- [ ] API and inbox UI
- [ ] Daily scheduler and tracing
- [ ] Evaluation suite
- [ ] Full Docker setup
