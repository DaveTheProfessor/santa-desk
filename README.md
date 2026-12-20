# Santa Desk: Move a prepaid Santa visit without charging twice

A single fictional booking, two owner decisions, and one Santa recording. No live payments, email, customer files or API keys. This is an offline fixture; OpenClaw and your chosen model still need their usual configuration. Model usage may cost money.

## Try it

Use Python 3.10+ with Tk. Tested on Windows. From this folder:

1. Copy the entire `skills/santa-desk` directory, including `riley.wav`, into the skills folder of a **test** OpenClaw workspace. Keep the original project intact. Start a fresh session with local Python permissions. Use the same computer and a folder the session can access.
2. Run `python family.py first.sqlite` with a **new** filename. Select both options, book the visit, and click **Demo: Later that week**. Leave this window open. The dates are fictional.
3. Send OpenClaw: “Run Santa Desk for the included Riley request using this database: [absolute path to first.sqlite]. Show me the proposal first.” Check the date and $25 credit. Reply with `approve` followed by a space and the exact SD identifier it returns. Refresh the family window.
4. Listen to the sample in the skill folder. Reply with `release` followed by a space and the exact PLAY identifier. Refresh and press Play. A repeated approval should not create a second confirmation or delivery.
5. Use a different new database for each take. The IDs are unique to that run.

## Verify the result

Run `python -m unittest discover -s . -v` and `python rehearse.py`. The rehearsal needs Tk and uses a temporary database, simulated owner and mocked speaker. The 10 tests cover full slots, stale and incorrect approvals, duplicates, missing or changed audio and credit preservation.

For a shell-only start, run the following in order and continue at step 3 using the absolute path to second.sqlite:

```sh
python skills/santa-desk/desk.py --db second.sqlite start
python skills/santa-desk/desk.py --db second.sqlite book
python skills/santa-desk/desk.py --db second.sqlite later
```

Inspect the result with `python skills/santa-desk/desk.py --db second.sqlite status SANTA-100`. Expect revision 2, credit_cents 2500, simulated_confirmations 1 and greeting.deliveries 1 after both approvals.

## Scope

Owner approval is enforced in the OpenClaw conversation, not by CLI authentication. The local operator is trusted. Do not expose the CLI as a service or connect this sandbox to real systems. The schema is in desk.py. No environment variables, production credentials or third-party Python packages are required. The bundled fictional voice sample was pre-rendered locally using VoiceStudio and VoxCPM2. No voice model or profile is included.
