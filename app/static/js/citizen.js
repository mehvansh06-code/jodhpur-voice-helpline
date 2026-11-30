let recognition = null;
let verifyRecognition = null;
let isRecording = false;
let currentTicketData = null;
let activeVerifyTicketId = null;

function escapeHtml(str) {
  if (!str) return "";
  const div = document.createElement("div");
  div.textContent = String(str);
  return div.innerHTML;
}

document.addEventListener("DOMContentLoaded", () => {
  initSpeechRecognition();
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
    console.error("Config fetch failed", e);
  }
}

function initSpeechRecognition() {
  const micBtn = document.getElementById("mic-btn");
  const statusText = document.getElementById("voice-status");

  if (!("webkitSpeechRecognition" in window) && !("SpeechRecognition" in window)) {
    statusText.textContent = "ब्राउज़र में स्पीच रिकॉग्निशन उपलब्ध नहीं है। कृपया नीचे दिए गए नमूना बटनों का उपयोग करें।";
    return;
  }

  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  recognition = new SpeechRec();
  recognition.lang = "hi-IN";
  recognition.continuous = false;
  recognition.interimResults = false;

  recognition.onstart = () => {
    isRecording = true;
    micBtn.classList.add("recording");
    statusText.textContent = "🔴 सुन रहे हैं... कृपया अपनी समस्या बताएं (Listening...)";
  };

  recognition.onresult = async (event) => {
    const transcript = event.results[0][0].transcript;
    statusText.textContent = "विश्लेषण किया जा रहा है... (Analyzing grievance...)";
    await handleCapturedSpeech(transcript);
  };

  recognition.onerror = (event) => {
    console.error("Speech error", event.error);
    isRecording = false;
    micBtn.classList.remove("recording");
    statusText.textContent = `आवाज रिकॉर्डिंग त्रुटि: ${event.error}। पुनः प्रयास करें।`;
  };

  recognition.onend = () => {
    isRecording = false;
    micBtn.classList.remove("recording");
  };

  micBtn.addEventListener("click", () => {
    if (isRecording) {
      recognition.stop();
    } else {
      try {
        recognition.start();
      } catch (err) {
        console.error(err);
      }
    }
  });
}

async function handleCapturedSpeech(transcript) {
  const convCard = document.getElementById("conversation-card");
  convCard.style.display = "block";
  document.getElementById("transcript-text").textContent = `"${transcript}"`;

  try {
    const nluRes = await fetch("/api/voice/understand", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: transcript })
    });
    if (!nluRes.ok) throw new Error("NLU failed");
    const nlu = await nluRes.json();

    const geoRes = await fetch("/api/geo/resolve-location", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ colony_text: nlu.colony_text || transcript })
    });
    if (!geoRes.ok) throw new Error("Geo resolution failed");
    const geo = await geoRes.json();

    // If ambiguous or needs confirmation, present candidates for citizen selection
    if (geo.needs_confirmation && geo.candidates && geo.candidates.length > 0) {
      renderCandidateSelection(transcript, nlu, geo);
      return;
    }

    const finalWard = geo.ward_no || 83;
    const finalZone = geo.zone || "Zone-6";
    const finalColony = (geo.candidates && geo.candidates.length > 0) ? geo.candidates[0].name : (nlu.colony_text || "Jodhpur City");

    setupConfirmation(transcript, nlu, finalWard, finalZone, finalColony, geo.lat, geo.lng, geo.method);
  } catch (err) {
    alert("त्रुटि: " + err.message);
  }
}

function renderCandidateSelection(transcript, nlu, geo) {
  const dialog = document.getElementById("confirmation-dialog");
  let html = `
    <div style="font-size: 0.95rem; font-weight: 700; color: #92400e; margin-bottom: 8px;">
      📍 कृपया अपना सही क्षेत्र/वार्ड चुनें (Select Exact Location):
    </div>
    <div style="display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px;">
  `;

  geo.candidates.forEach(cand => {
    html += `
      <button class="btn btn-outline" style="border: 1px solid var(--primary); font-size: 0.85rem;" onclick="selectCandidate('${escapeHtml(cand.name)}', ${cand.ward_no}, '${escapeHtml(cand.zone)}', ${cand.lat}, ${cand.lng})">
        👉 ${escapeHtml(cand.name)} (वार्ड ${cand.ward_no}, ${escapeHtml(cand.zone)})
      </button>
    `;
  });

  html += `</div>`;
  dialog.innerHTML = html;

  window._pendingSelection = { transcript, nlu };
  speakBrowserText("कृपया अपना सही वार्ड या क्षेत्र चुनें।");
}

function selectCandidate(name, wardNo, zone, lat, lng) {
  if (!window._pendingSelection) return;
  const { transcript, nlu } = window._pendingSelection;
  setupConfirmation(transcript, nlu, wardNo, zone, name, lat, lng, "candidate_selected");
}

function setupConfirmation(transcript, nlu, wardNo, zone, colony, lat, lng, method) {
  document.getElementById("detected-category").textContent = `${nlu.category} (${nlu.summary})`;
  document.getElementById("detected-location").textContent = `वार्ड ${wardNo} (${zone}) - ${colony}`;
  document.getElementById("detected-urgency").textContent = `${nlu.urgency} (SLA: ${getSlaHours(nlu.category)}h)`;

  currentTicketData = {
    transcript: transcript,
    category: nlu.category,
    urgency: nlu.urgency,
    colony_text: colony,
    ward_no: wardNo,
    zone: zone,
    lat: lat || 26.2995,
    lng: lng || 73.0410,
    location_method: method || "colony_match"
  };

  const spokenQuestion = `समझ आया: ${colony} में ${nlu.summary}। वार्ड ${wardNo} दर्ज किया गया है। क्या यह सही है?`;
  
  const dialog = document.getElementById("confirmation-dialog");
  dialog.innerHTML = `
    <div style="font-size: 0.95rem; font-weight: 600; color: var(--primary);" id="confirmation-spoken-text">
      "${spokenQuestion}"
    </div>
    <div style="display: flex; gap: 12px; margin-top: 14px;">
      <button id="btn-confirm-ticket" class="btn btn-success" onclick="confirmTicketCreation()">
        ✅ हाँ, शिकायत दर्ज करें (Confirm)
      </button>
      <button id="btn-cancel-ticket" class="btn btn-outline" onclick="resetVoiceFlow()">
        🔄 पुनः बोलें (Retry)
      </button>
    </div>
  `;

  speakBrowserText(spokenQuestion);
}

function getSlaHours(cat) {
  const map = { DEAD_ANIMAL: 6, SEWERAGE: 6, GARBAGE: 24, WATER_LOGGING: 24, STRAY_CATTLE: 24, STREET_LIGHT: 48, ROAD_REPAIR: 168 };
  return map[cat] || 24;
}

function speakBrowserText(text) {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "hi-IN";
    utterance.rate = 0.95;
    window.speechSynthesis.speak(utterance);
  }
}

async function confirmTicketCreation() {
  if (!currentTicketData) return;

  const btn = document.getElementById("btn-confirm-ticket");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "दर्ज हो रहा है...";
  }

  try {
    const res = await fetch("/api/tickets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(currentTicketData)
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const ticket = await res.json();

    document.getElementById("confirmation-dialog").style.display = "none";
    const successBox = document.getElementById("ticket-success-box");
    successBox.style.display = "block";
    document.getElementById("success-ticket-no").textContent = `Ticket #${escapeHtml(ticket.ticket_no)} (Ward ${ticket.ward_no})`;
    document.getElementById("success-ticket-msg").textContent = ticket.spoken_confirmation;

    speakBrowserText(ticket.spoken_confirmation);
  } catch (err) {
    alert("त्रुटि: शिकायत दर्ज नहीं हो सकी। " + err.message);
  }
}

function resetVoiceFlow() {
  document.getElementById("conversation-card").style.display = "none";
  document.getElementById("confirmation-dialog").style.display = "block";
  document.getElementById("ticket-success-box").style.display = "none";
  document.getElementById("voice-status").textContent = "माइक पर क्लिक करें और बोलें (Click mic to speak)";
  currentTicketData = null;
  window._pendingSelection = null;
}

function simulateSampleComplaint(type) {
  const samples = {
    sewerage: "पावटा सी रोड पर नाली ओवरफ्लो हो रही है बदबू से बुरा हाल है तुरंत ठीक करवाएं",
    dead_animal: "शास्त्री नगर सेक्टर ए में सड़क किनारे एक मृत कुत्ता पड़ा है",
    garbage: "सरदारपुरा गोल बिल्डिंग के पास कचरे का भारी ढेर लगा है तीन दिन से सफाई नहीं हुई"
  };
  const text = samples[type] || samples.sewerage;
  document.getElementById("voice-status").textContent = "नमूना शिकायत दर्ज की जा रही है...";
  handleCapturedSpeech(text);
}

// Anti-Fraud Verification Lookup Flow
async function loadVerifyPrompt() {
  const ticketInput = document.getElementById("verify-ticket-input").value.trim();
  activeVerifyTicketId = null;
  document.getElementById("verify-prompt-box").style.display = "none";
  document.getElementById("verify-result-box").style.display = "none";

  if (!ticketInput) return;

  try {
    const listRes = await fetch("/api/tickets");
    if (!listRes.ok) throw new Error("Could not fetch tickets");
    const tickets = await listRes.json();
    const t = tickets.find(item => item.ticket_no.toLowerCase() === ticketInput.toLowerCase() || item.id === parseInt(ticketInput));

    if (!t) {
      alert("टिकट नहीं मिला। कृपया सही टिकट नंबर दर्ज करें।");
      return;
    }

    activeVerifyTicketId = t.id;
    const promptRes = await fetch(`/api/tickets/${t.id}/verify-prompt`);
    if (!promptRes.ok) throw new Error("Could not load prompt");
    const promptData = await promptRes.json();

    document.getElementById("verify-prompt-box").style.display = "block";
    document.getElementById("verify-prompt-text").textContent = `"${promptData.hindi_prompt}"`;

    speakBrowserText(promptData.hindi_prompt);
  } catch (err) {
    alert("त्रुटि: " + err.message);
  }
}

async function submitVerifyResponse(answer) {
  if (!activeVerifyTicketId) return;

  try {
    const res = await fetch(`/api/tickets/${activeVerifyTicketId}/verify-response`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer: answer })
    });
    const result = await res.json();

    const resBox = document.getElementById("verify-result-box");
    resBox.style.display = "block";

    if (result.status === "REOPENED_ESCALATED") {
      resBox.style.background = "#fef2f2";
      resBox.style.border = "1px solid #fecaca";
      resBox.style.color = "#991b1b";
      resBox.innerHTML = `
        <strong>🚨 FALSE CLOSURE DETECTED (झूठा समाधान अस्वीकृत)!</strong><br>
        नागरिक ने समाधान को अस्वीकार किया। टिकट पुनः खोला गया और <strong>मेयर डैशबोर्ड (Level ${result.escalation_level})</strong> को एस्केलेट किया गया।
      `;
      speakBrowserText("आपकी शिकायत पुनः खोल दी गई है और सीधे मेयर कार्यालय को एस्केलेट की गई है।");
    } else if (result.status === "CLOSED_VERIFIED") {
      resBox.style.background = "#ecfdf5";
      resBox.style.border = "1px solid #a7f3d0";
      resBox.style.color = "#065f46";
      resBox.innerHTML = `
        <strong>✅ नागरिक सत्यापन सफल (Verified Closed)!</strong><br>
        नागरिक द्वारा पुष्टि के बाद टिकट को आधिकारिक रूप से सत्यापित बंद (Closed) मार्क किया गया।
      `;
      speakBrowserText("धन्यवाद। आपके सत्यापन के बाद कार्य को आधिकारिक रूप से बंद किया गया।");
    } else {
      resBox.style.background = "#fffbeb";
      resBox.style.border = "1px solid #fde68a";
      resBox.style.color = "#92400e";
      resBox.innerHTML = `<strong>सूचना:</strong> ${escapeHtml(result.message)}`;
    }
  } catch (err) {
    alert("त्रुटि: " + err.message);
  }
}

function startVoiceVerification() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    alert("ब्राउज़र में स्पीच रिकॉग्निशन उपलब्ध नहीं है। कृपया हाँ या नहीं बटन दबाएं।");
    return;
  }
  const vRec = new SpeechRec();
  vRec.lang = "hi-IN";
  vRec.continuous = false;
  vRec.interimResults = false;
  const btn = document.getElementById("verify-mic-btn");
  if (btn) btn.textContent = "🔴 सुन रहे हैं... (Listening...)";

  vRec.onresult = async (event) => {
    const transcript = event.results[0][0].transcript;
    if (btn) btn.textContent = `🎙️ "${transcript}"`;
    await submitVerifyResponse(transcript);
  };
  vRec.onerror = () => {
    if (btn) btn.textContent = "🎙️ बोलकर जवाब दें (Speak Answer)";
  };
  vRec.onend = () => {
    if (btn) btn.textContent = "🎙️ बोलकर जवाब दें (Speak Answer)";
  };
  vRec.start();
}
