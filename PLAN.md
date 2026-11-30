# PLAN.md: Voice Helpline that checks the work was done (Build for Bharat, Round 2)

Theme: Public infrastructure and civic services (the organizers' own example is "voice-based grievance filing", so filing alone is the most crowded idea; our product is what happens AFTER filing).
Deadline: Mon 30 Nov 2026, 11:59 PM IST. Target: submit by ~6 PM Monday.
Schedule: Sun 29 Nov = core build. Mon 30 Nov = real-user tests, video, deck, clean-clone test, submit.

## 0. First prompt for your coding agent (copy-paste)

> Read PLAN.md fully. Build in the order of section 14, committing after every step with a clear message. Write all code fresh in this repo; do NOT copy code from any other repository. Never commit real keys, real phone numbers or real citizen data. After each step run `docker compose up --build` from a clean state and confirm the main screen loads with NO `.env` file. Build core features first (steps 1-9); live gateways (Sarvam, telephony, WhatsApp) come last and stay optional. Never invent API endpoints or model names: read the provider's current docs. Stop and ask only if a step is blocked.

## 1. Positioning (read this before building anything)

**One line:** the helpline that checks whether the work was actually done.

Filing a complaint by voice should take about 10 seconds in the demo. Everything else that the product does is the point: route to the right ward owner, alert them, and verify closure with the citizen by voice, with a Mayor map that shows where closures were disputed.

**Core insight (ours, to be backed with numbers from user tests in section 12):** a logged complaint often never reaches the person who can fix it, so citizens chase through WhatsApp groups, and nobody can verify closure.

**Why we are hard to copy (our "cornered resources"):**
1. We have lived this problem with the Mayor's office, and can run the pilot there.
2. We already operate a text-based helpline with role portals, 100-ward boundaries, SLAs and escalation; the voice layer attaches to something real.
3. Real ward and zone polygons and a colony list for Jodhpur, so a spoken place becomes a ward without asking for a ward number.
4. Municipal-level routing (ward incharge, zone officer), which statewide helplines do not reach.
5. Closure evidence: verification rate and disputed-closure rate per ward, from the citizen's own answer.

**Where we are exposed, and how the plan handles it:**
- Others may also build escalation and dashboards: we lead with closure evidence from real tests, not feature lists.
- Our call and WhatsApp are simulated: label them SIMULATED everywhere, and say in the video what is real.
- The earlier system is pre-existing: disclose it fully (section 2) and email the organizers.

### Honest disclosure (put in README and deck; wording may be tuned but not weakened)

A WhatsApp text-based Mayor Helpline for Jodhpur already exists (built by the team before Round 2). It has a Hindi/Marwari Gemini agent, SLA policies, an escalation log, a citizen-verification state, role portals and a 100-ward map, but no speech recognition. This repository is a new standalone project. **Reused:** ward and zone boundary data, the complaint category list, and SLA/escalation ideas. **New in Round 2, written from scratch in this repo:** voice intake and replies, colony-to-ward matching, the simulated dispatch panel (call and WhatsApp), voice-based closure verification, and the Mayor dashboard. No code, keys, directories or citizen data from the earlier system are included.

## 2. Hard hackathon rules (violations fail the submission)

1. Public GitHub repo; root `docker-compose.yml` starts the app with one command (`docker compose up --build`).
2. The app opens on a mapped port (e.g. `3000:3000`) and shows the real main screen, not a default server page.
3. It starts and shows its main screen with NO secret keys and NO `.env` file. A feature that needs a key shows "key not set" or falls back to the keyless mode, never a 500 error.
4. `.env.example` lists every environment variable with dummy placeholders.
5. Code written by the team during the hackathon; about 300+ lines of own code; no starter template with small edits.
6. YouTube demo: public or unlisted, 3:00 or less, shows the product working. Vimeo/Drive are rejected. Aim for 2:45.
7. Pitch deck PDF: text is read, not images. Must cover problem and solution; who it is for and how many; what it depends on and the risks if those services get costly or stop; launch plan. Keep to 12 pages.
8. Links and deck are checked within about a minute of submitting; a failure returns the draft by email. Submit early.
9. Repo stays public until the Round 2 results at least (until Round 3 ends if shortlisted).
10. Live link is optional. If given: public URL, the same prototype as the repo, hosted by us.

## 3. Stack

One container, no Node build step.
- **Backend:** FastAPI (Python 3.12), one uvicorn worker (so the background sweep runs once). JSON API, Server-Sent Events, static pages.
- **DB:** SQLite (WAL) on a Docker volume.
- **Frontend:** plain HTML, CSS, vanilla JS (Alpine optional). Leaflet vendored into `static/vendor/`.
- **Maps:** ward polygons draw from local GeoJSON with no internet. Base map tiles need internet; if they fail, polygons still render on a plain background.
- **Voice (two tiers):**
  - Tier 1 keyless: Chrome Web Speech API (`webkitSpeechRecognition`, `hi-IN`) and browser `speechSynthesis` (`hi-IN`). Needs Chrome, internet and a secure context (localhost is fine; a deployed link needs HTTPS).
  - Tier 2 optional: Sarvam AI speech-to-text and text-to-speech when a key is set. Read Sarvam's current docs for endpoints and model names; do not guess.
  - Fail-safe: typed text box and a "play sample Hindi complaint" button (clips in `static/vendor/audio/`), so grading never depends on a microphone.
- **Understanding (two tiers):** Tier 1 keyword rules over Hindi/Hinglish; Tier 2 optional Gemini (or any LLM) JSON extraction validated against a schema, falling back to Tier 1 on any failure.
- **Dispatch (two tiers):**
  - Tier 1 default, simulated: on a new ticket the Incharge page rings (Web Audio tone), shows an "Incoming officer call" modal that speaks the alert with browser TTS, and a simulated WhatsApp card with transcript, map link and "Mark work completed". Everything simulated is labelled "SIMULATED".
  - Tier 2 optional, live: a telephony voice provider and Meta WhatsApp Cloud API only if env keys are set. Live mode may contact ONLY numbers in `DISPATCH_ALLOWLIST` (the team's own phones). Build this last, keep it minimal.
- Every page shows a status badge `Mode: Simulated (Keyless)` or `Mode: Live Gateway`, and a "Prototype, not an official service" banner. Do not use the Nagar Nigam logo or seal without permission.

## 4. Repo layout

```
/
  PLAN.md  README.md  Dockerfile  docker-compose.yml  .env.example  .gitignore
  app/
    main.py  config.py  db.py  models.py
    voice.py nlu.py geo.py tickets.py sla.py dispatch.py seed.py closure.py
    data/
      wards_100.geojson  zones_8.geojson   # only after publishing is confirmed (section 13)
      colonies.csv                         # supplied by the team
      officers.csv                         # synthetic names, fake numbers
    static/
      index.html incharge.html dashboard.html
      css/style.css  js/citizen.js incharge.js dashboard.js
      vendor/leaflet/  vendor/audio/
  tests/ test_geo.py test_nlu.py test_tickets.py test_closure.py test_dispatch.py test_flow.py
```

## 5. Data model (SQLite)

- `tickets`: id, ticket_no (e.g. JOD-2026-1042), created_at, category, urgency, ward_no, zone, colony_text, lat, lng, location_method (gps|colony|confirmed), transcript, language, audio_path (nullable), status, sla_deadline, assigned_officer_id, resolved_at, citizen_verified (null|yes|no|no_response), verify_attempts, reopen_count, escalation_level (0 ward incharge, 1 zone officer, 2 Mayor/commissioner), false_closure_flag.
- Statuses: `OPEN`, `ASSIGNED`, `RESOLVED_PENDING_VERIFY`, `CLOSED_VERIFIED`, `REOPENED_ESCALATED`. **Overdue is derived** (now > sla_deadline and not closed). A ticket whose citizen never answers stays `RESOLVED_PENDING_VERIFY` after the officer's "resolved" and counts as **unverified**, not closed; after 2 attempts it is flagged `no_response` and shown in its own colour. Unverified closures are visible, not silently accepted.
- `ticket_events`: id, ticket_id, timestamp, actor (CITIZEN|INCHARGE|SYSTEM|MAYOR), event_type (CREATED, DISPATCH_CALL_SIM, DISPATCH_WHATSAPP_SIM, OFFICER_RESOLVED, VERIFY_ASKED, VERIFY_NO_REOPENED, VERIFY_YES_CLOSED, VERIFY_NO_RESPONSE, SLA_BREACHED, ESCALATED), notes. This is the audit trail.
- `officers`: id, name, designation, ward_no, zone, phone. **Phones are obviously fake** (e.g. `+91-00000-00042`), never realistic mobile numbers.
- `dispatch_logs`: id, ticket_id, channel (PHONE_CALL|WHATSAPP), recipient, payload_preview, status (SIMULATED|SENT|FAILED|BLOCKED_NOT_ALLOWLISTED), timestamp.
- `colonies` loaded from CSV: name, aliases (Hindi + Roman), lat, lng, default_ward.

## 6. API

- `POST /api/voice/transcribe` (audio) -> `{text, provider}` or `{error:"key_not_set"}` (page then uses browser speech).
- `POST /api/voice/understand` `{text}` -> `{category, urgency, colony_text, summary, confidence, provider}`
- `POST /api/geo/resolve-location` `{colony_text?, lat?, lng?}` -> `{ward_no, zone, lat, lng, method}` or `{needs_confirmation:true, candidates:[...]}`. Never silently default to a ward.
- `POST /api/tickets` -> creates ticket, triggers simulated (or live) dispatch, returns `{ticket_no, spoken_confirmation}` (built from the ticket's category and colony).
- `GET /api/tickets?ward_no=&status=&escalation_level=` and `GET /api/tickets/{id}`
- `POST /api/tickets/{id}/dispatch` (officer acknowledges) and `POST /api/tickets/{id}/resolve` (officer) -> `RESOLVED_PENDING_VERIFY`
- `GET /api/tickets/{id}/verify-prompt` -> text built from the ticket (category + colony), Hindi and English.
- `POST /api/tickets/{id}/verify-response` `{answer: yes|no}`: yes -> `CLOSED_VERIFIED`; no -> `REOPENED_ESCALATED`, `false_closure_flag=1`, `escalation_level += 1`, event logged.
- `GET /api/dispatch/events` (SSE) for the Incharge page to ring live.
- `POST /api/admin/fast-forward` `{hours}` shifts the app clock so overdue tickets escalate and unanswered verifications time out (demo only, labelled).
- `GET /api/dashboard/stats` -> per ward: open, overdue, verified-closed, disputed (false closure), unverified, escalation counts; zone rollups; city-wide **verified-closure rate** and **disputed-closure rate**.
- `GET /health` -> `{status, db, mode, keys_configured:{sarvam,llm,telephony,whatsapp}}`

## 7. Understanding and location

| Category | Example keywords (Hindi + Roman, extend) | Urgency | SLA (demo default) |
|---|---|---|---|
| DEAD_ANIMAL | मरा हुआ, कुत्ता, गाय, mara hua, dead | CRITICAL | 6 h |
| SEWERAGE | सीवर, नाली, गंदा पानी, overflow, gutter | CRITICAL | 6 h |
| GARBAGE | कचरा, गंदगी, ढेर, kachra, safai | URGENT | 24 h |
| WATER_LOGGING | जलभराव, पानी भरा, paani bhara | URGENT | 24 h |
| STRAY_CATTLE | आवारा, सांड, stray, cattle | NORMAL | 24 h |
| STREET_LIGHT | लाइट, बत्ती, अंधेरा, andhera | NORMAL | 48 h |
| ROAD_REPAIR | सड़क, गड्ढा, gaddha, pothole | NORMAL | 168 h |

SLA hours are configurable demo defaults; replace with the Nagar Nigam's real policy if available.

Ward resolution order: (1) GPS or map tap, point-in-polygon on `wards_100.geojson`, then zone from `zones_8.geojson`; (2) colony text matched to `colonies.csv` with rapidfuzz (normalise Devanagari/Roman, aliases, threshold about 80), then (1) on its coordinates; (3) ambiguous or low score returns `needs_confirmation` with the top 3 candidates, and the page asks the citizen by voice and on screen. Record `location_method` on the ticket.

## 8. Dispatch and verification experience

**Officer alert (simulated by default):** on ticket creation the Incharge page rings and speaks, e.g. "Ward {n} mein {category} ki shikayat darj hui hai. Urgency {urgency}. SLA {hours} ghante." Buttons: Accept and Mark Resolved. A WhatsApp-style card shows ticket id, colony, countdown, transcript, a play button for the citizen's recording, and a map link. All labelled SIMULATED.

**Citizen verification (simulated by default):** after "Mark Resolved", the Citizen page's ticket tracker speaks the verify prompt and listens for "haan" or "nahi", with Yes/No buttons as fallback (this stands in for an automated call). "Nahi" reopens, escalates and flags the ward on the dashboard. No answer after the fast-forwarded window marks it unverified.

## 9. Screens

1. **Citizen (`/`)**: large mic button, Hindi-first with English toggle. Fast path (about 10 seconds): record, show transcript, speak back "Samajh aaya: ..., sahi hai?", confirm, resolve location (colony heard, or "share my location", or confirm a candidate), show and speak the ticket number. Also: typed box, sample-audio buttons, "My ticket" tracker where verification happens.
2. **Incharge (`/incharge`)**: zero-login officer/ward selector, live incoming-call modal, simulated WhatsApp feed, ticket list with time left, Dispatch / Mark Resolved.
3. **Dashboard (`/dashboard`)**: Leaflet map of 100 wards coloured green (all within SLA or verified closed), yellow (open within SLA), red (overdue), purple/flashing (disputed closure), grey hatch (unverified closure). Tiles at the top: **verified-closure rate** and **disputed-closure rate**. Scoreboard of best and worst wards, zone rollups, ticket drill-down with the full event trail, and a "Fast-forward 6h" button.

Style: high contrast, big touch targets, Devanagari-friendly fonts (system fallback if not vendored).

## 10. Seed data

About 30 synthetic tickets across 15+ wards (about 16 open or verified-closed, 6 overdue, 4 disputed-closure, 2 unverified-closure, 2 critical active tickets ready for the live demo). Synthetic officers with fake numbers. Idempotent: seeds only when the DB is empty (`SEED_DEMO=1` default).

## 11. What is real vs simulated (put this table in the README and deck)

| Feature | Status in the prototype |
|---|---|
| Voice input and spoken replies | Real (browser speech by default, Sarvam if keyed) |
| Complaint understanding | Real (keyword rules; LLM if keyed) |
| Ward from location or colony | Real (polygons and colony list) |
| Ticket lifecycle, SLA, escalation, audit trail | Real |
| Officer phone call and WhatsApp | Simulated (labelled); live adapters optional |
| Citizen verification call | Simulated in browser; same logic as a call |
| Dashboard and closure statistics | Real, on synthetic seed data |

## 12. Human tasks (not for the agent)

- **Real-user tests (Monday morning), the heart of the pitch:** (a) 5 people (Nagar Nigam staff and citizens) file a complaint unaided: record success, time taken and quotes; (b) call 10 citizens whose complaints were marked closed in the existing system and ask whether it was really fixed (use the script in Appendix B, get consent, no recordings of real people in the video). Put the real counts in the deck.
- **Colony list:** 40-60 Jodhpur colonies with ward numbers or rough coordinates, plus Hindi/Roman spellings, into `colonies.csv`. If not ready, the agent starts with a small placeholder list.
- **Organizers:** send the email in Appendix A.
- **Competitor check:** before naming Indore 311, Rajasthan Sampark or any other service on a slide, verify its current features from its official page and cite them. Do not assert what they do or lack from memory.
- **Wispr Flow evidence:** the organizers want the build done with Wispr Flow. Keep 2-3 short screen clips of dictating requirements, prompts and the README.
- **Security:** rotate the Cloudflare token found in the old repo's `scripts/setup_permanent_domain.py`. Never publish `scripts/`, `scratch/` or seed-directory files from the old repos.

## 13. Do-not list

1. Do not copy code, scripts, seed files, tokens or phone numbers from the old repositories.
2. Do not commit `.env`, real keys, real citizen data, or realistic phone numbers.
3. Do not let a missing key throw a 500. Fall back or show "key not set".
4. Do not claim anything the code does not do. Calls and WhatsApp are labelled simulated or roadmap in the UI, README, video and deck. The deck and code are checked against each other.
5. Do not publish `wards_100.geojson` and `zones_8.geojson` until the team confirms they come from public or official sources and are fine to publish. If not, generate a simplified synthetic ward grid and say so.
6. Do not show real citizens' audio, real officials' details, or other portals' content in the video.
7. Do not put statistics in the deck without a cited source or our own test behind them.

## 14. Build order

```
Phase 1: foundation (~1.5 h)
  1. Scaffold: FastAPI, Dockerfile, compose, health route, index page, README skeleton, .env.example.
     Confirm clean `docker compose up --build` shows the main screen on port 3000 with no .env.
  2. DB schema, models, idempotent seed (30 tickets, fake officers).
  3. geo.py: polygons + colonies, point-in-polygon, fuzzy matching, ambiguity case, tests.

Phase 2: core logic (~2.5 h)
  4. nlu.py: keyword engine first, LLM path second; tests on 20 Hindi/Hinglish phrases.
  5. tickets.py + sla.py + closure.py: lifecycle, events, SLA, escalation, verification, no-response handling, fast-forward; tests.
  6. dispatch.py: SIMULATED queues + SSE (live adapters NOT built yet).

Phase 3: screens (~3 h)
  7. Citizen page: mic, browser STT/TTS, fast path, sample audio, typed box, tracker with voice verification.
  8. Incharge page: ringing modal, simulated WhatsApp card, resolve buttons.
  9. Dashboard: ward map, disputed/unverified highlights, closure-rate tiles, scoreboard, fast-forward.

Phase 4: upgrades and deliverables
  10. Optional Sarvam STT/TTS behind voice.py (key-gated, with fallback).
  11. Clean-clone end-to-end test in a fresh directory; README (real vs simulated table, disclosure, env vars).
  12. OPTIONAL, only if time remains: minimal live telephony/WhatsApp adapters with DISPATCH_ALLOWLIST.
  13. Monday: real-user tests, video, deck PDF, early submission on HackOS by ~6 PM.
```

## 15. Deck outline (PDF, at most 12 pages, text-heavy)

1. **Title and claim:** "The helpline that checks whether the work was actually done."
2. **Problem and insight:** logged complaints don't reach the ward owner; citizens chase via WhatsApp groups; closure can't be verified. Use our own test numbers.
3. **Why existing options leave this gap:** after verifying each one's current features from official pages, state in one line each what they do and what they do not cover (statewide helplines, city apps, WhatsApp groups). No unverified claims.
4. **Solution and flow:** voice complaint (10 seconds) -> ward by polygon -> officer alert -> voice verification -> Mayor closure map.
5. **Who it is for and how many:** citizens who cannot fill a form, field officers, Mayor/commissioner; Jodhpur has 100 wards and 8 zones; number of urban local bodies in India with a cited source.
6. **Evidence:** results of the unaided-filing tests and the closed-complaint calls (counts, quotes).
7. **Voice approach:** browser speech plus optional Sarvam; Hindi/Hinglish; confirm-before-create and error recovery.
8. **Closure verification and escalation ladder**, including the unverified state.
9. **Built today vs roadmap:** the real vs simulated table, plus the disclosure about the earlier system.
10. **Dependencies and risks (table):** speech provider, LLM, telephony, WhatsApp, hosting. For each: what it does, current cost (from the provider's pricing page, with the date checked), what happens if it becomes costly or stops (the fallback). Per-complaint cost estimate counting the dispatch call, the verification call and speech, with the arithmetic shown.
11. **Launch plan:** pilot in selected Jodhpur wards with the Nagar Nigam, then citywide; WhatsApp and phone channels next; buyer is the municipal corporation; why we can start (access to the Mayor's office, live system).
12. **Team and what is next.**

## 16. Video script (target 2:45, hard limit 3:00)

- 0:00-0:20 Problem and insight in two sentences, own screens only.
- 0:20-0:50 Fast path: citizen speaks in Hindi, system confirms by voice, ward and ticket appear (keep it quick).
- 0:50-1:25 Incharge page rings (labelled simulated); WhatsApp-style card with map link; officer marks resolved.
- 1:25-2:05 Verification: citizen is asked by voice if it was fixed and says "nahi"; ticket reopens, escalates; show the event trail.
- 2:05-2:35 Dashboard: ward turns purple, closure-rate tiles update, Fast-forward 6h shows overdue and unverified wards; one line on the real test numbers.
- 2:35-2:55 One line on what is real vs simulated, `docker compose up --build` with no `.env`, and what is next.
- Record a backup take using typed or sample input in case the mic fails.

## 17. Final checklist (Monday)

- [ ] Fresh clone in a new folder: `docker compose up --build` shows the main screen with no `.env`.
- [ ] README: run steps, env vars, real vs simulated table, disclosure paragraph. `.env.example` present.
- [ ] No secrets or real phone numbers in files or git history (`git log -p | grep -iE "key|token|secret"`).
- [ ] Repo public; video public/unlisted and under 3:00; deck PDF text is selectable.
- [ ] Deck claims match what the code does; every statistic has a source or our own test behind it.
- [ ] A friend downloads from GitHub and starts it.
- [ ] Submit by ~6 PM Monday (deadline 11:59 PM).

---

## Appendix A: email to the organizers (send tonight)

To: wispr.support@scaler.com
Subject: Round 2 question: building on an earlier project (Build for Bharat, team Vansh Mehta)

Hello,
Our team (Vansh Mehta, Puru Sharma, Devansh Agarwal) is building for the Civic services theme. We previously built a text-based, WhatsApp complaint helpline for Jodhpur Nagar Nigam. It has no speech recognition. For Round 2 we are creating a new, separate public repository with all code written fresh during the window: voice intake and replies, location-to-ward matching, voice verification of closure, and a dashboard. We will reuse only public boundary data and our category and SLA ideas, and we will disclose the earlier system clearly in the README and the deck. Does this meet the rule that code must be written by us during the hackathon? Please let us know if you need anything changed.
Thank you,
Vansh Mehta

## Appendix B: short script for the closed-complaint calls (get consent first)

"Namaste, I am Vansh. I am working on a project to improve the Nagar Nigam complaint system. Do you have two minutes? You filed a complaint about [issue] near [place]. The record says it was resolved. Was the work actually done? (yes / no / partly) How long did it take? Did anyone tell you it was closed? Would you have preferred to be asked by a voice call before it was closed?" Record counts only (yes / no / partly / no answer), not names, unless the person agrees.
