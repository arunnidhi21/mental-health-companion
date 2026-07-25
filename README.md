# Mental Health Support Companion

A full-stack conversational AI project demonstrating **safety-first system
design** for a sensitive domain. It's built as a supportive check-in
companion — not a therapy replacement — and the interesting engineering
problem isn't "can it talk," it's **"how do you make sure it never fails
dangerously."**

**Live demo:** _add your deployed link here once live_

## Why this framing

A generative model alone is not a safe way to respond to someone expressing
suicidal ideation — it might say something well-intentioned but harmful, or
simply miss the signal. The core idea of this project: **the safety layer
never depends on the generative layer.** Crisis detection is deterministic,
auditable, and runs before any generative response is even considered.

## Architecture

```
User message
     |
     v
crisis_detector.assess()   <- regex/keyword safety gate, always runs first
     |
     +-- HIGH risk  -> hard-coded crisis response (988 line, etc.) -- STOP
     |
     +-- else ------> mood_tracker.log()   (sentiment scoring, -1 to +1)
                              |
                              v
                    responder.generate()   <- template (offline) or LLM
                              |
                              v
                    reply + risk level + mood trend -> React frontend
```

**Backend** (`backend/`, FastAPI):
- `crisis_detector.py` — safety-critical module. Regex-based detection
  across three risk tiers (high / moderate / low). High risk always returns
  a hard-coded response with real crisis-line info — the generative model
  never sees that turn.
- `mood_tracker.py` — lightweight, explainable sentiment scoring (a small
  valence lexicon) used to plot mood trends across a session.
- `chatbot_engine.py` — orchestrates a turn: safety check -> mood logging
  -> response generation -> distress-streak tracking (nudges toward
  professional help after sustained heavy conversation).
- `main.py` — FastAPI wrapper exposing `/session`, `/chat`, `/mood/{id}`,
  `/health` as REST endpoints.

**Frontend** (React + Vite):
- Chat interface with a "Presence" panel showing a live safety-tone
  indicator and a mood trend visualization built from the session's
  sentiment scores.

## Key design decisions

1. **Deterministic safety gate, not a generative one.** High-risk messages
   get a fixed, pre-written response — a conscious trade-off, sacrificing
   conversational flexibility for predictability where it matters most.

2. **Regex over exact-match keywords.** An earlier version used exact-phrase
   matching and missed verb-tense variants like "hurting myself." Switched
   to regex patterns to catch inflection. This is a real limitation worth
   naming: keyword systems have a recall ceiling, which is exactly the
   argument for layering a trained classifier on top in a real deployment.

3. **Recall over precision for crisis detection.** A false positive (asking
   "are you okay?" when someone's fine) costs almost nothing. A false
   negative could cost a life. Every threshold is tuned toward
   over-triggering, not under-triggering.

4. **Pluggable generative backend.** `TemplateResponder` works fully offline
   (no API keys needed). `LLMResponder` documents exactly how to wire in a
   real model — the safety and mood-tracking code doesn't change at all
   when the backend is swapped. This separation of concerns is the most
   reusable idea in the project.

5. **Distress-streak detection.** Sustained heavy conversation (4+
   consecutive moderate/high turns) triggers a nudge toward professional
   help, not just isolated crisis messages.

## Limitations

- Keyword/regex detection has a real recall ceiling — sarcasm, misspellings,
  and indirect language can slip through. The code is structured so a
  trained classifier can be dropped in later without changing anything else.
- The sentiment lexicon is small and simple; a production system would use
  a fine-tuned emotion classifier.
- This is a portfolio/demo project, not a validated clinical tool, and
  should never be presented as one.

## Running it locally

**Backend:**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Frontend** (in a separate terminal):
```bash
npm install
cp .env.example .env
npm run dev
```

Then open the printed `localhost` URL.

## Running the safety test suite
```bash
cd backend
python3 test_crisis_detector.py
```
