// --- CONFIG ---
const SENSOR_IDS = ["MOTOR1", "MOTOR2", "MOTOR3", "MOTOR4"]; // adjust as needed
const SOCKET_BASE = `ws://${window.location.host}/ws/sensor/`;

// Keep chart objects
let sensorCharts = {};
let viewMode = "1";

// Create sensor panel
function createSensorPanel(sensorId) {
    const container = document.createElement("div");
    container.className = "sensor-panel";
    container.id = `panel-${sensorId}`;
    container.innerHTML = `
    <h3>${sensorId}</h3>
    <button id="toggleSound-${sensorId}">🔔 Toggle Alert</button>
    <label>Undercurrent: <input type="number" id="min-${sensorId}" value="10"></label>
    <label>Overcurrent: <input type="number" id="max-${sensorId}" value="50"></label>
    <canvas id="chart-${sensorId}" height="150"></canvas>
  `;
    document.getElementById("sensorContainer").appendChild(container);

    const ctx = container.querySelector(`#chart-${sensorId}`).getContext("2d");
    const chart = new Chart(ctx, {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                label: "Current (A)",
                data: [],
                borderColor: "blue",
                fill: false
            }]
        },
        options: { responsive: true, maintainAspectRatio: false }
    });

    sensorCharts[sensorId] = { chart, alertEnabled: true };

    // Toggle sound alert
    document.getElementById(`toggleSound-${sensorId}`).addEventListener("click", () => {
        sensorCharts[sensorId].alertEnabled = !sensorCharts[sensorId].alertEnabled;
    });

    // WebSocket connection
    const socket = new WebSocket(`${SOCKET_BASE}${sensorId}/`);
    socket.onmessage = (event) => {
        const data = JSON.parse(event.data);
        const value = data.value;
        const now = new Date().toLocaleTimeString();

        chart.data.labels.push(now);
        chart.data.datasets[0].data.push(value);

        if (chart.data.labels.length > 20) {
            chart.data.labels.shift();
            chart.data.datasets[0].data.shift();
        }
        chart.update();

        // Alert logic
        const min = parseFloat(document.getElementById(`min-${sensorId}`).value);
        const max = parseFloat(document.getElementById(`max-${sensorId}`).value);
        if (sensorCharts[sensorId].alertEnabled && (value < min || value > max)) {
            playBuzzer();
        }
    };
}

// Simple beep
function playBuzzer() {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    osc.type = "square";
    osc.frequency.setValueAtTime(440, ctx.currentTime);
    osc.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.2);
}

// Render dashboard
function renderDashboard() {
    document.getElementById("sensorContainer").innerHTML = "";
    sensorCharts = {};

    if (viewMode === "scroll") {
        SENSOR_IDS.forEach(id => createSensorPanel(id));
    } else {
        const num = parseInt(viewMode);
        SENSOR_IDS.slice(0, num).forEach(id => createSensorPanel(id));
    }
}

// Dropdown change
document.getElementById("viewMode").addEventListener("change", (e) => {
    viewMode = e.target.value;
    renderDashboard();
});

// Init
renderDashboard();
