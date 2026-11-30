# Jodhpur Nagar Nigam Voice Helpline (Round 2 Prototype)
### Scaler x Wispr Hackathon ("India Runs on Voice") — Theme: Public Infrastructure & Civic Services

> **One-Line Product:** The municipal helpline that checks whether the work was actually done.  
> A citizen speaks a grievance in Hindi ➔ point-in-polygon resolves the exact ward ➔ system places an automated alert call & WhatsApp message to the field incharge ➔ once resolved, an automated voice call dials the citizen to verify closure. Saying "No" reopens the ticket and escalates directly to the Mayor's command center.

---

## ⚡ Quickstart (1 Command, Zero-Secret Keyless Startup)

This prototype complies strictly with Hackathon Rule #2 & #3: it starts with **NO secret keys, NO `.env` file**, and works 100% offline out-of-the-box.

```bash
# Clone the repository
git clone https://github.com/mehvansh06-code/jodhpur-voice-helpline.git
cd jodhpur-voice-helpline

# Run single container on mapped port 3000
docker compose up --build
```

Open your browser at: **[http://localhost:3000](http://localhost:3000)**

### Pre-configured Endpoints
- **`/`**: Citizen Voice Grievance Portal & Anti-Fraud Verification Lookup
- **`/incharge`**: Ward Incharge Portal with Web Audio phone ringing & simulated WhatsApp cards
- **`/dashboard`**: Mayor Command Center with 100-Ward Spatial Choropleth & Fast-Forward SLA Clock
- **`/health`**: Automated grader health check (`{"status": "healthy", "mode": "Simulated (Keyless)"}`)

---

## 📊 Real vs. Simulated Capabilities

| Feature | Prototype Status | Implementation Detail |
| :--- | :--- | :--- |
| **Voice Speech-to-Text & Spoken Replies** | **Real** | Web Speech API (`webkitSpeechRecognition`, `hi-IN`) + Browser `speechSynthesis`. Optional Sarvam AI (`saaras:v1`/`bulbul:v1`) when key is set. |
| **Hindi/Hinglish NLU Intent Extraction** | **Real** | Vectorized keyword engine matching 8 civic categories (`DEAD_ANIMAL`, `SEWERAGE`, etc.) + Gemini schema fallback. |
| **Ward Spatial Resolution** | **Real** | Point-in-polygon ray casting over `wards_100.geojson` + rapidfuzz colony matcher with Devanagari aliases. |
| **Ticket Lifecycle & Audit Trail** | **Real** | SQLite (WAL mode) tracking full event audit trail (`CREATED` ➔ `OFFICER_RESOLVED` ➔ `VERIFY_NO_REOPENED`). |
| **Officer Phone Call & WhatsApp** | **Simulated (Default)** | Web Audio synthesizer phone ringtone + interactive incoming call modal + simulated WhatsApp card. Live Twilio/Meta adapters activate if `.env` keys exist. |
| **Citizen Anti-Fraud Verification Callback** | **Real Logic** | Citizen is prompted by voice *"Was the work done?"*; answering "No" flags false closure and escalates on Mayor's map. |
| **100-Ward Choropleth Heatmap** | **Real** | Leaflet.js rendering 100 Jodhpur wards colored by OK (Green), In-Progress (Yellow), Overdue (Red), and Disputed (Purple). |

---

## 🏛️ Ethical Disclosure

A WhatsApp text-based Mayor Helpline for Jodhpur was previously developed by our team before Round 2 (handling SLA definitions and ward boundaries). **This repository is a completely new, standalone, voice-first system written 100% from scratch during Round 2.** 

- **Reused:** Jodhpur public ward & zone boundary GeoJSON data, the 8-category municipal taxonomy, and SLA policies.
- **New in Round 2 (Freshly Authored):** Voice intake and audio confirmations, colony-to-ward fuzzy spatial matcher, simulated officer dispatch panel (ringing modal & WhatsApp card), voice closure verification state machine, and Mayor choropleth dashboard.
- No legacy application code, private citizen data, or production API tokens are included in this repository.

---

## ⚙️ Environment Variables (`.env.example`)

The application starts keyless by default. If you wish to enable live cloud gateways, copy `.env.example` to `.env`:

```env
PORT=3000
DB_PATH=helpline.db
SEED_DEMO=1

# Optional: Sarvam AI STT & TTS
SARVAM_API_KEY=

# Optional: Google Gemini NLU
GEMINI_API_KEY=

# Optional: Twilio Voice Outbound Telephony
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=

# Optional: Meta WhatsApp Cloud API
WHATSAPP_API_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=

# Strict Safety Allowlist: Outbound calls/messages in live mode only go to these numbers
DISPATCH_ALLOWLIST=
```

---

## 🧪 Testing

Run the automated test suite covering GeoJSON spatial point-in-polygon, Hindi NLU extraction, and anti-fraud ticket lifecycle:

```bash
pytest tests/
```
