let map = null;
let geojsonLayer = null;
let currentStats = null;
let wardsGeoData = null;

function escapeHtml(str) {
  if (!str) return "";
  const div = document.createElement("div");
  div.textContent = String(str);
  return div.innerHTML;
}

document.addEventListener("DOMContentLoaded", () => {
  initMap();
  loadDashboard();
  loadSystemConfig();
  initSSEListener();
});

function initSSEListener() {
  if (!window.EventSource) return;
  const evtSource = new EventSource("/api/dispatch/events");
  evtSource.onmessage = (event) => {
    try {
      const parsed = JSON.parse(event.data);
      if (parsed.event) {
        loadDashboard();
      }
    } catch (e) {}
  };
}

async function loadSystemConfig() {
  try {
    const res = await fetch("/api/config");
    if (!res.ok) return;
    const data = await res.json();
    const badge = document.getElementById("system-mode-badge");
    if (badge) badge.textContent = `Mode: ${data.mode}`;
  } catch (e) {}
}

function initMap() {
  map = L.map("leaflet-map").setView([26.28, 73.02], 12);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "© OpenStreetMap contributors"
  }).addTo(map);

  loadGeoJSON();
}

async function loadGeoJSON() {
  try {
    const res = await fetch("/api/geo/wards-geojson");
    if (!res.ok) return;
    wardsGeoData = await res.json();
    renderGeoJsonLayer();
  } catch (e) {
    console.error("Failed to load wards GeoJSON", e);
  }
}

function getWardStyle(feature) {
  const wardNo = parseInt(feature.properties.ward_no || feature.properties.Ward_No || 1);
  let color = "#10b981";
  let fillOpacity = 0.55;

  if (currentStats && currentStats.ward_stats) {
    const wStat = currentStats.ward_stats.find(w => w.ward_no === wardNo);
    if (wStat) {
      if (wStat.disputed > 0) {
        color = "#8b5cf6";
        fillOpacity = 0.85;
      } else if (wStat.overdue > 0) {
        color = "#ef4444";
        fillOpacity = 0.8;
      } else if (wStat.open > 0) {
        color = "#f59e0b";
        fillOpacity = 0.65;
      } else if (wStat.unverified > 0) {
        color = "#64748b";
        fillOpacity = 0.6;
      }
    }
  }

  return {
    fillColor: color,
    weight: 1.5,
    opacity: 1,
    color: "#ffffff",
    fillOpacity: fillOpacity
  };
}

function renderGeoJsonLayer() {
  if (!wardsGeoData || !map) return;

  if (geojsonLayer) {
    map.removeLayer(geojsonLayer);
  }

  geojsonLayer = L.geoJSON(wardsGeoData, {
    style: getWardStyle,
    onEachFeature: (feature, layer) => {
      const wardNo = parseInt(feature.properties.ward_no || 1);
      layer.bindTooltip(`वार्ड ${wardNo}`, { permanent: false, direction: "center" });
      layer.on({
        click: () => inspectWard(wardNo),
        mouseover: (e) => {
          e.target.setStyle({ weight: 3, color: "#1e3a8a", fillOpacity: 0.9 });
        },
        mouseout: (e) => {
          geojsonLayer.resetStyle(e.target);
        }
      });
    }
  }).addTo(map);
}

async function loadDashboard() {
  try {
    const res = await fetch("/api/dashboard/stats");
    if (!res.ok) return;
    currentStats = await res.json();

    const city = currentStats.city_stats;
    document.getElementById("stat-total").textContent = city.total_tickets;
    document.getElementById("stat-verified-rate").textContent = `${city.verified_closure_rate}%`;
    document.getElementById("stat-disputed-rate").textContent = `${city.disputed_closure_rate}%`;
    document.getElementById("stat-overdue").textContent = city.overdue_tickets;

    const offset = currentStats.simulated_clock_offset_hours || 0;
    document.getElementById("clock-offset-text").textContent =
      `सिमुलेशन क्लॉक: वर्तमान समय (${offset >= 0 ? '+' : ''}${offset} घंटे फास्ट-फॉरवर्ड)`;

    renderPriorityWards();
    renderGeoJsonLayer();
  } catch (err) {
    console.error("Dashboard stats error", err);
  }
}

function renderPriorityWards() {
  const container = document.getElementById("priority-wards-list");
  if (!currentStats || !currentStats.ward_stats) return;

  const priority = [...currentStats.ward_stats]
    .filter(w => w.disputed > 0 || w.overdue > 0)
    .sort((a, b) => (b.disputed * 2 + b.overdue) - (a.disputed * 2 + a.overdue))
    .slice(0, 5);

  if (priority.length === 0) {
    container.innerHTML = "<p style='color: #10b981;'>सभी वार्ड स्वस्थ हैं। कोई विवाद या ओवरड्यू नहीं।</p>";
    return;
  }

  container.innerHTML = priority.map(w => `
    <div style="background: #f8fafc; padding: 10px; border-radius: 6px; margin-bottom: 8px; border-left: 4px solid ${w.disputed > 0 ? '#8b5cf6' : '#ef4444'};">
      <div style="display: flex; justify-content: space-between; font-weight: 700;">
        <span style="color: var(--primary);">वार्ड ${parseInt(w.ward_no)} (${escapeHtml(w.zone)})</span>
        <button class="btn btn-outline" style="padding: 2px 8px; font-size: 0.75rem;" onclick="inspectWard(${parseInt(w.ward_no)})">देखें</button>
      </div>
      <div style="color: var(--text-muted); font-size: 0.8rem; margin-top: 4px;">
        ${w.disputed > 0 ? `🚨 <strong>${w.disputed} झूठे समाधान विवादित</strong> | ` : ''}
        ${w.overdue > 0 ? `⚠️ <strong>${w.overdue} SLA ओवरड्यू</strong> | ` : ''}
        कुल: ${w.total}
      </div>
    </div>
  `).join("");
}

async function inspectWard(wardNo) {
  const title = document.getElementById("drilldown-title");
  const content = document.getElementById("drilldown-content");

  title.textContent = `वार्ड ${wardNo} निरीक्षण (Ward ${wardNo} Details)`;
  content.innerHTML = "<p>डेटा लोड हो रहा है...</p>";

  try {
    const res = await fetch(`/api/tickets?ward_no=${wardNo}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const tickets = await res.json();

    const wStat = currentStats ? currentStats.ward_stats.find(w => w.ward_no === wardNo) : null;

    content.innerHTML = `
      <div style="background: #eff6ff; padding: 12px; border-radius: 8px; margin-bottom: 14px;">
        <div style="font-weight: 700; color: var(--primary);">वार्ड अधिकारी संपर्क (Incharge):</div>
        <div style="font-size: 0.85rem; color: #334155; margin-top: 4px;">
          नाम: <strong>Sanitation Inspector</strong><br>
          फोन: <strong>+91-00000-${String(wardNo).padStart(5, '0')}</strong><br>
          ज़ोन: <strong>${escapeHtml(wStat ? wStat.zone : 'Zone-1')}</strong>
        </div>
      </div>

      <div style="font-weight: 700; margin-bottom: 8px; color: var(--text-main);">वार्ड शिकायतें (${tickets.length}):</div>
      ${tickets.length === 0 ? '<p style="color: var(--text-muted);">कोई शिकायत नहीं।</p>' : ''}
      <div style="max-height: 280px; overflow-y: auto;">
        ${tickets.map(t => `
          <div style="background: white; border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; font-size: 0.85rem;">
            <div style="display: flex; justify-content: space-between;">
              <span style="font-weight: 700; color: var(--primary);">#${escapeHtml(t.ticket_no)}</span>
              <span style="font-size: 0.75rem; padding: 1px 6px; border-radius: 3px; background: ${t.false_closure_flag ? '#f3e8ff' : (t.status === 'CLOSED_VERIFIED' ? '#dcfce7' : '#fef3c7')}; color: ${t.false_closure_flag ? '#7e22ce' : (t.status === 'CLOSED_VERIFIED' ? '#15803d' : '#b45309')}; font-weight: 600;">
                ${t.false_closure_flag ? 'FALSE CLOSURE' : escapeHtml(t.status)}
              </span>
            </div>
            <div style="color: var(--text-muted); font-size: 0.8rem; margin-top: 2px;">
              ${escapeHtml(t.category)} - ${escapeHtml(t.colony_text)}
            </div>
            <div style="font-size: 0.75rem; color: #475569; margin-top: 4px;">
              "${escapeHtml(t.transcript.slice(0, 70))}..."
            </div>
          </div>
        `).join("")}
      </div>
    `;
  } catch (err) {
    content.innerHTML = `<p style="color: var(--danger);">त्रुटि: ${escapeHtml(err.message)}</p>`;
  }
}

async function fastForwardHours(hours) {
  try {
    const res = await fetch("/api/admin/fast-forward", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ hours: hours })
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    alert(`⏩ ${data.message}`);
    loadDashboard();
  } catch (err) {
    alert("त्रुटि: " + err.message);
  }
}
