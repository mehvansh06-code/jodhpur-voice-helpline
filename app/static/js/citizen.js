let recognition = null;
let isRecording = false;
let currentTicketData = null;
let activeVerifyTicketId = null;

document.addEventListener("DOMContentLoaded", () => {
  initSpeechRecognition();
  loadSystemConfig();
});

async function loadSystemConfig() {
  try {
    const res = await fetch("/api/config");
    const data = await res.json();
    const badge = document.getElementById("system-mode-badge");
    if (badge) {
      badge.textContent = `Mode: ${data.mode}`;
    }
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

  // 1. NLU Understand
  const nluRes = await fetch("/api/voice/understand", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: transcript })
  });
  const nlu = await nluRes.json();

  // 2. Geo Resolve Location
  const geoRes = await fetch("/api/geo/resolve-location", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ colony_text: nlu.colony_text || transcript })
  });
  const geo = await geoRes.json();

  const finalWard = geo.ward_no || 42;
  const finalZone = geo.zone || "Zone-4";
  const finalColony = (geo.candidates && geo.candidates.length > 0) ? geo.candidates[0].name : (nlu.colony_text || "Jodhpur City");

  document.getElementById("detected-category").textContent = `${nlu.category} (${nlu.summary})`;
  document.getElementById("detected-location").textContent = `वार्ड ${finalWard} (${finalZone}) - ${finalColony}`;
  document.getElementById("detected-urgency").textContent = `${nlu.urgency} (SLA: ${getSlaHours(nlu.category)}h)`;

  currentTicketData = {
    transcript: transcript,
    category: nlu.category,
    urgency: nlu.urgency,
    colony_text: finalColony,
    ward_no: finalWard,
    zone: finalZone,
    lat: geo.lat || 26.2995,
    lng: geo.lng || 73.0410,
    location_method: geo.method || "colony_match"
  };

  const spokenQuestion = `समझ आया: ${finalColony} में ${nlu.summary}। वार्ड ${finalWard} दर्ज किया गया है। क्या यह सही है?`;
  document.getElementById("confirmation-spoken-text").textContent = `"${spokenQuestion}"`;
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
  btn.disabled = true;
  btn.textContent = "दर्ज हो रहा है...";

  try {
    const res = await fetch("/api/tickets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(currentTicketData)
    });
    const ticket = await res.json();

    document.getElementById("confirmation-dialog").style.display = "none";
    const successBox = document.getElementById("ticket-success-box");
    successBox.style.display = "block";
    document.getElementById("success-ticket-no").textContent = `Ticket #${ticket.ticket_no} (Ward ${ticket.ward_no})`;
    document.getElementById("success-ticket-msg").textContent = ticket.spoken_confirmation;

    speakBrowserText(ticket.spoken_confirmation);
  } catch (err) {
    alert("त्रुटि: शिकायत दर्ज नहीं हो सकी। " + err);
  } finally {
    btn.disabled = false;
    btn.textContent = "✅ हाँ, शिकायत दर्ज करें (Confirm)";
  }
}

function resetVoiceFlow() {
  document.getElementById("conversation-card").style.display = "none";
  document.getElementById("confirmation-dialog").style.display = "block";
  document.getElementById("ticket-success-box").style.display = "none";
  document.getElementById("voice-status").textContent = "माइक पर क्लिक करें और बोलें (Click mic to speak)";
  currentTicketData = null;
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
  if (!ticketInput) return;

  try {
    // Find ticket by ticket_no or list
    const listRes = await fetch("/api/tickets");
    const tickets = await listRes.json();
    const t = tickets.find(item => item.ticket_no === ticketInput || item.id === parseInt(ticketInput));

    if (!t) {
      alert("टिकट नहीं मिला। कृपया सही टिकट नंबर दर्ज करें।");
      return;
    }

    activeVerifyTicketId = t.id;
    const promptRes = await fetch(`/api/tickets/${t.id}/verify-prompt`);
    const promptData = await promptRes.json();

    document.getElementById("verify-prompt-box").style.display = "block";
    document.getElementById("verify-prompt-text").textContent = `"${promptData.hindi_prompt}"`;
    document.getElementById("verify-result-box").style.display = "none";

    speakBrowserText(promptData.hindi_prompt);
  } catch (err) {
    alert("त्रुटि: " + err);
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

    if (answer === "no") {
      resBox.style.background = "#fef2f2";
      resBox.style.border = "1px solid #fecaca";
      resBox.style.color = "#991b1b";
      resBox.innerHTML = `
        <strong>🚨 FALSE CLOSURE DETECTED (झूठा समाधान अस्वीकृत)!</strong><br>
        नागरिक ने समाधान को अस्वीकार किया। टिकट पुनः खोला गया और <strong>मेयर डैशबोर्ड (Level ${result.escalation_level})</strong> को एस्केलेट किया गया।
      `;
      speakBrowserText("आपकी शिकायत पुनः खोल दी गई है और सीधे मेयर कार्यालय को एस्केलेट की गई है।");
    } else {
      resBox.style.background = "#ecfdf5";
      resBox.style.border = "1px solid #a7f3d0";
      resBox.style.color = "#065f46";
      resBox.innerHTML = `
        <strong>✅ नागरिक सत्यापन सफल (Verified Closed)!</strong><br>
        नागरिक द्वारा पुष्टि के बाद टिकट को आधिकारिक रूप से सत्यापित बंद (Closed) मार्क किया गया।
      `;
      speakBrowserText("धन्यवाद। आपके सत्यापन के बाद कार्य को आधिकारिक रूप से बंद किया गया।");
    }
  } catch (err) {
    alert("त्रुटि: " + err);
  }
}
