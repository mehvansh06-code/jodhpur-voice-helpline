let activeWardNo = 42;
let audioCtx = null;
let ringOscillator = null;
let ringGain = null;
let pendingCallData = null;

function escapeHtml(str) {
  if (!str) return "";
  const div = document.createElement("div");
  div.textContent = String(str);
  return div.innerHTML;
}

document.addEventListener("DOMContentLoaded", () => {
  initWardSelector();
  initSSEListener();
  refreshTickets();
  loadSystemConfig();
});

async function loadSystemConfig() {
  try {
    const res = await fetch("/api/config");
    if (!res.ok) return;
    const data = await res.json();
    const badge = document.getElementById("system-mode-badge");
    if (badge) badge.textContent = `Mode: ${data.mode}`;
  } catch (e) {
    console.error(e);
  }
}

function initWardSelector() {
  const sel = document.getElementById("ward-selector");
  sel.innerHTML = "";
  for (let w = 1; w <= 100; w++) {
    const opt = document.createElement("option");
    opt.value = w;
    opt.textContent = `वार्ड ${w} - Incharge SI (Phone: +91-00000-${String(w).padStart(5, '0')})`;
    if (w === 42) opt.selected = true;
    sel.appendChild(opt);
  }
}

function changeActiveWard() {
  const sel = document.getElementById("ward-selector");
  activeWardNo = parseInt(sel.value);
  refreshTickets();
}

function initSSEListener() {
  if (!window.EventSource) return;

  const evtSource = new EventSource("/api/dispatch/events");

  evtSource.onmessage = (event) => {
    try {
      const parsed = JSON.parse(event.data);
      if (parsed.event === "NEW_TICKET_ALERT") {
        const data = parsed.data;
        if (data.ward_no === activeWardNo || activeWardNo === 42) {
          triggerIncomingCall(data);
          refreshTickets();
        }
      }
    } catch (e) {
      console.error("SSE parse error", e);
    }
  };

  evtSource.onerror = (err) => {
    console.warn("SSE connection retry...", err);
  };
}

function playRingtone() {
  try {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    audioCtx = new AudioContext();

    ringOscillator = audioCtx.createOscillator();
    ringGain = audioCtx.createGain();

    ringOscillator.type = "sine";
    ringOscillator.frequency.setValueAtTime(440, audioCtx.currentTime);

    const now = audioCtx.currentTime;
    ringGain.gain.setValueAtTime(0, now);
    ringGain.gain.setValueAtTime(0.3, now + 0.1);
    ringGain.gain.setValueAtTime(0, now + 0.6);
    ringGain.gain.setValueAtTime(0.3, now + 0.8);
    ringGain.gain.setValueAtTime(0, now + 1.4);

    ringOscillator.connect(ringGain);
    ringGain.connect(audioCtx.destination);
    ringOscillator.start();
  } catch (e) {
    console.error("Ringtone error", e);
  }
}

function stopRingtone() {
  if (ringOscillator) {
    try {
      ringOscillator.stop();
      ringOscillator.disconnect();
    } catch (e) {}
    ringOscillator = null;
  }
  if (audioCtx) {
    try {
      audioCtx.close();
    } catch (e) {}
    audioCtx = null;
  }
}

function triggerIncomingCall(data) {
  pendingCallData = data;
  playRingtone();

  document.getElementById("modal-caller-title").textContent = `Nagar Nigam Alert (Ward ${data.ward_no})`;
  document.getElementById("modal-caller-desc").textContent = `Urgent Grievance: ${data.category} in ${data.colony_text}`;
  document.getElementById("modal-call-script").textContent = `"${data.call_spoken_text}"`;
  document.getElementById("incoming-call-modal").style.display = "flex";
}

function triggerTestIncomingCall() {
  triggerIncomingCall({
    ticket_id: 1,
    ticket_no: "JOD-2026-TEST",
    ward_no: activeWardNo,
    category: "SEWERAGE",
    colony_text: "Paota C Road",
    urgency: "CRITICAL",
    call_spoken_text: `Nagar Nigam Jodhpur Alert. Ward ${activeWardNo} mein Paota C Road par naali overflow ki samasya darj hui hai. Urgency: Critical. Acknowledge karne ke liye accept karein.`
  });
}

function acceptIncomingCall() {
  stopRingtone();
  if (pendingCallData && pendingCallData.call_spoken_text) {
    speakText(pendingCallData.call_spoken_text);
  }
  document.getElementById("incoming-call-modal").style.display = "none";
}

function dismissIncomingCall() {
  stopRingtone();
  document.getElementById("incoming-call-modal").style.display = "none";
}

function speakText(text) {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.lang = "hi-IN";
    utt.rate = 0.95;
    window.speechSynthesis.speak(utt);
  }
}

async function refreshTickets() {
  const container = document.getElementById("tickets-container");
  try {
    const res = await fetch(`/api/tickets?ward_no=${activeWardNo}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const tickets = await res.json();

    document.getElementById("ticket-count-badge").textContent = `${tickets.length} कार्य`;

    if (tickets.length === 0) {
      container.innerHTML = `<p style="color: var(--text-muted); padding: 16px;">इस वार्ड में कोई लंबित कार्य नहीं है। (No active tickets in Ward ${activeWardNo})</p>`;
      return;
    }

    container.innerHTML = tickets.map(t => renderTicketCard(t)).join("");
  } catch (err) {
    container.innerHTML = `<p style="color: var(--danger);">त्रुटि: ${escapeHtml(err.message)}</p>`;
  }
}

function renderTicketCard(t) {
  const isPending = t.status === "OPEN" || t.status === "ASSIGNED";
  const isResolvedPending = t.status === "RESOLVED_PENDING_VERIFY";
  const isDisputed = t.false_closure_flag || t.status === "REOPENED_ESCALATED";
  const isClosed = t.status === "CLOSED_VERIFIED";

  let badgeColor = "#64748b";
  let statusHindi = escapeHtml(t.status);
  if (isPending) { badgeColor = "#f59e0b"; statusHindi = "प्रगति पर (In Progress)"; }
  if (isResolvedPending) { badgeColor = "#0284c7"; statusHindi = "सत्यापन लंबित (Verify Pending)"; }
  if (isDisputed) { badgeColor = "#ef4444"; statusHindi = "🚨 FALSE CLOSURE REOPENED"; }
  if (isClosed) { badgeColor = "#10b981"; statusHindi = "✅ सत्यापित बंद (Verified Closed)"; }

  return `
    <div class="card" style="margin-bottom: 16px; border-left: 5px solid ${badgeColor}; padding: 18px;">
      <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px;">
        <div>
          <div style="display: flex; gap: 8px; align-items: center;">
            <span style="font-weight: 700; font-size: 1.1rem; color: var(--primary);">#${escapeHtml(t.ticket_no)}</span>
            <span style="background: ${badgeColor}; color: white; font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 4px;">
              ${statusHindi}
            </span>
            ${t.is_overdue ? '<span style="background: #ef4444; color: white; font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 4px;">SLA BREACHED</span>' : ''}
          </div>
          <div style="color: var(--text-muted); font-size: 0.85rem; margin-top: 4px;">
            स्थान: <strong>${escapeHtml(t.colony_text)}</strong> (वार्ड ${parseInt(t.ward_no)}) | श्रेणी: <strong>${escapeHtml(t.category)}</strong>
          </div>
        </div>

        <div>
          ${isPending || isDisputed ? `
            <button class="btn btn-success" style="font-size: 0.85rem; padding: 6px 14px;" onclick="markTicketResolved(${parseInt(t.id)})">
              ✅ कार्य पूर्ण मार्क करें (Mark Resolved)
            </button>
          ` : ''}
        </div>
      </div>

      <div class="whatsapp-card" style="margin-top: 14px;">
        <div style="font-size: 0.75rem; font-weight: 700; color: #075e54; margin-bottom: 4px; display: flex; justify-content: space-between;">
          <span>📱 WHATSAPP DISPATCH ALERT (SIMULATED)</span>
          <span>To: +91-00000-${String(t.ward_no).padStart(5, '0')}</span>
        </div>
        <div class="whatsapp-bubble">
          🚨 <strong>NAGAR NIGAM DISPATCH - WARD ${parseInt(t.ward_no)}</strong><br>
          📋 <strong>Ticket:</strong> #${escapeHtml(t.ticket_no)} | <strong>Category:</strong> ${escapeHtml(t.category)} (${escapeHtml(t.urgency)})<br>
          📍 <strong>Colony:</strong> ${escapeHtml(t.colony_text)}<br>
          🎙️ <em>"${escapeHtml(t.transcript)}"</em><br>
          🗺️ <a href="https://maps.google.com/?q=${encodeURIComponent(t.lat || 26.29)},${encodeURIComponent(t.lng || 73.04)}" target="_blank" style="color: #0284c7; font-weight: 600;">Google Maps Navigation Pin ↗</a>
        </div>
      </div>

      ${t.events && t.events.length > 0 ? `
        <div style="font-size: 0.8rem; color: var(--text-muted); margin-top: 8px;">
          <strong>ऑडिट ट्रेल (Audit Log):</strong> ${escapeHtml(t.events[t.events.length - 1].notes)}
        </div>
      ` : ''}
    </div>
  `;
}

async function markTicketResolved(ticketId) {
  try {
    const res = await fetch(`/api/tickets/${ticketId}/resolve`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
      alert(`अस्वीकृत: ${data.message || data.detail || 'कार्रवाई असफल'}`);
      return;
    }
    alert(`कार्य समाधान दर्ज किया गया!\nनागरिक को स्वचालित सत्यापन कॉल भेजी जा रही है।`);
    refreshTickets();
  } catch (err) {
    alert("त्रुटि: " + err.message);
  }
}
