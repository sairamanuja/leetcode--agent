# LeetCode Practice Agent

This project prepares a daily batch of 10 LeetCode solutions with persistent browser state,
selection memory, retry-aware prompting, candidate solution files, and daily logs.

It intentionally uses a manual submission gate: the agent opens the problem and pastes the
candidate solution, then you review and submit in the browser. It does not bypass CAPTCHA,
impersonate human interaction, or perform unattended submissions.

## Features

- Selects 10 unsolved problems by default: 4 Easy, 5 Medium, 1 Hard.
- Filters out premium problems and questions below the configured acceptance rate.
- Avoids duplicate solves using `memory.json`.
- Rotates topics across arrays, hashing, two pointers, sliding window, stack, queue,
  linked list, binary search, trees, graphs, and DP.
- Uses Chromium with a persistent profile under `browser_state/chromium`.
- Pauses for manual login if no LeetCode session is found.
- Generates Python3 `class Solution` code via OpenAI or an OpenAI-compatible local server.
- Saves every generated candidate under `candidate_solutions/`.
- Logs each run to `logs/YYYY-MM-DD.txt`.
- Caps retries per problem with `MAX_RETRIES_PER_PROBLEM`.

## Setup

```bash
cd /home/sai/Videos/agent/leetcode-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env
```

Edit `.env`:

```bash
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4.1-mini
```

For a local OpenAI-compatible server:

```bash
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_API_KEY=local
LLM_MODEL=your-model-name
```

## Run

```bash
python main.py
```

This repo is currently configured to use your installed Google Chrome `Default` profile:

```bash
BROWSER_CHANNEL=chrome
BROWSER_USER_DATA_DIR=/home/sai/.config/google-chrome
CHROME_PROFILE_DIRECTORY=Default
```

Close all Chrome windows before running the agent with that profile. Chrome locks active
profiles, so Playwright cannot control the same profile while regular Chrome is already open.

On first run, Chromium opens LeetCode. Log in manually, complete any CAPTCHA or MFA yourself,
then press Enter in the terminal. The session is reused on future runs.

For each problem:

1. The agent opens the problem.
2. It generates and pastes a Python3 solution.
3. You review it and click Submit manually.
4. Enter the visible verdict in the terminal, for example `accepted`, `wrong`, `runtime`,
   `tle`, `compile`, or `mle`.
5. Accepted problems are persisted to `memory.json`; failures are retried up to the configured cap.

## Scheduling

Because this implementation requires manual submission approval, use a user-visible scheduler.

Cron example:

```cron
0 19 * * * cd /home/sai/Videos/agent/leetcode-agent && . .venv/bin/activate && python main.py
```

For unattended servers, run in a desktop session with display access because headed Chromium is
the default.

## Files

- `main.py` - daily orchestration.
- `leetcode_api.py` - problem selection and problem extraction.
- `solver.py` - LLM prompting, code cleanup, syntax validation.
- `browser.py` - Chromium profile, login pause, problem navigation, editor paste.
- `memory.py` - persistent solved-slug memory.
- `utils/` - text cleanup and daily logging helpers.
- `prompts/solve.txt` - editable solution prompt.

## Operational Notes

- Keep `HEADLESS=false` for reliable login and review.
- If LeetCode changes its editor DOM, `browser.py` is the only file that should usually need
  selector updates.
- If the selected set has fewer than 10 eligible questions, lower `MIN_ACCEPTANCE_RATE` or add
  more solved history from your account into `memory.json`.
