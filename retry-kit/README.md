# Did the calendar say no, or did it not answer?

A fictional booking proposal loses its reply. On retry the slot is open, full or unreachable. The right next actions are to ask the owner, offer alternatives or wait, respectively. No booking is approved. Each run uses a fresh in-memory database.

From the Santa Desk repository root, use Python 3.11+:

    python retry-kit/compare.py

This checks the revised adapter offline, without a model. For a real comparison, install a local Ollama model with structured output support, start Ollama and run:

    python retry-kit/compare.py --model qwen3:1.7b

The optional run sends only the fixture to the local Ollama service. It prints JSON lines for the original tool, a rechecking adapter (corrected), prompt changes alone (prompt_only) and both changes (guided). Each case permits at most three choices. Compare steps, correct, input/output tokens and wall time. A wrong choice is a result, not a test failure. Results vary by model and machine. This is a local adaptation of the experiment, with no Sentry telemetry or API key. To try another agent replace chat() and return the same message and token fields.
