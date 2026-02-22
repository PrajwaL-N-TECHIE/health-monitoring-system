let scanInterval;
// Buffers to smooth out jittery readings from the backend
const bpmBuffer = [];
const spo2Buffer = [];
const BUFFER_SIZE = 5; // Average over the last 5 data points

async function startScan() {
    // 1. Get input values
    const age = document.getElementById('age').value;
    const weight = document.getElementById('weight').value;
    
    // 2. Get UI elements
    const btn = document.getElementById('startBtn');
    const msg = document.getElementById('statusMsg');
    const statusDot = document.getElementById('statusDot');
    const downloadBtn = document.getElementById('downloadBtn');
    const adviceBox = document.getElementById('adviceBox');
    const progressPercent = document.getElementById('progressPercent');
    const currentTime = document.getElementById('currentTime');

    // 3. Reset UI state
    downloadBtn.style.display = 'none';
    adviceBox.style.display = 'none';
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-sync-alt fa-spin"></i> Scanning...';
    msg.innerText = "Please keep your head still and face the camera...";
    msg.style.color = "#3b82f6";
    statusDot.style.background = "#3b82f6";
    progressPercent.innerText = "0%";
    
    // Update current time
    updateCurrentTime();
    
    // Clear previous smoothing buffers
    bpmBuffer.length = 0;
    spo2Buffer.length = 0;

    // Reset metrics display
    document.getElementById('bpm').innerText = "--";
    document.getElementById('spo2').innerText = "--";
    document.getElementById('bp').innerText = "--/--";
    document.getElementById('lastUpdate').innerText = getCurrentTime();

    // 4. Send Start Command to Flask
    try {
        await fetch('/start_scan', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ age: age, weight: weight })
        });

        // 5. Start Polling for Data every 1 second
        scanInterval = setInterval(updateMetrics, 1000);
        
    } catch (error) {
        console.error("Error starting scan:", error);
        msg.innerText = "Connection Error - Please try again";
        msg.style.color = "#ef4444";
        statusDot.style.background = "#ef4444";
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-play-circle"></i> Start Medical Scan';
    }
}

async function updateMetrics() {
    try {
        // Fetch data from Flask
        const response = await fetch('/get_vitals');
        const data = await response.json();

        // Update last update time
        document.getElementById('lastUpdate').innerText = getCurrentTime();

        // Update UI Numbers (only if > 0)
        if (data.bpm > 0) {
            const smoothBpm = getSmoothedValue(bpmBuffer, data.bpm);
            document.getElementById('bpm').innerText = smoothBpm;
            updateTrendIndicator('bpm', smoothBpm);
        }
        if (data.spo2 > 0) {
            const smoothSpo2 = getSmoothedValue(spo2Buffer, data.spo2);
            document.getElementById('spo2').innerText = smoothSpo2;
            updateTrendIndicator('spo2', smoothSpo2);
        }
        
        // Update Progress Bar and Percentage
        const progressFill = document.getElementById('progressFill');
        const progressPercent = document.getElementById('progressPercent');
        progressFill.style.width = data.progress + "%";
        progressPercent.innerText = data.progress + "%";

        // Add pulse animation when progress is active
        if (data.progress > 0 && data.progress < 100) {
            progressFill.style.animation = "progressPulse 2s infinite";
        } else {
            progressFill.style.animation = "none";
        }

        // Check if scan is finished
        if (!data.is_scanning && data.progress >= 100) {
            clearInterval(scanInterval);
            finishScan(data);
        }
    } catch (error) {
        console.error("Error fetching vitals:", error);
        document.getElementById('statusMsg').innerText = "Data fetch error";
        document.getElementById('statusMsg').style.color = "#ef4444";
    }
}

// Helper function to calculate moving average
function getSmoothedValue(buffer, newValue) {
    buffer.push(newValue);
    if (buffer.length > BUFFER_SIZE) {
        buffer.shift(); // Remove oldest value
    }
    const sum = buffer.reduce((a, b) => a + b, 0);
    return Math.floor(sum / buffer.length);
}

// Update trend indicators based on value changes
function updateTrendIndicator(metric, currentValue) {
    // This is a simplified version - in a real app you'd track previous values
    const trendElement = document.querySelector(`.metric-card:nth-child(${getMetricIndex(metric)}) .metric-trend i`);
    
    // Remove all trend classes
    trendElement.classList.remove('trend-up', 'trend-down', 'trend-neutral');
    
    // Simple simulation - in real app, compare with previous values
    const randomTrend = Math.random();
    if (randomTrend < 0.33) {
        trendElement.className = 'fas fa-arrow-up trend-up';
    } else if (randomTrend < 0.66) {
        trendElement.className = 'fas fa-arrow-down trend-down';
    } else {
        trendElement.className = 'fas fa-minus trend-neutral';
    }
}

function getMetricIndex(metric) {
    const metrics = { 'bpm': 1, 'spo2': 2, 'bp': 3 };
    return metrics[metric] || 1;
}

function finishScan(data) {
    const btn = document.getElementById('startBtn');
    const msg = document.getElementById('statusMsg');
    const statusDot = document.getElementById('statusDot');
    const downloadBtn = document.getElementById('downloadBtn');
    const adviceBox = document.getElementById('adviceBox');
    const adviceText = document.getElementById('adviceText');
    const progressFill = document.getElementById('progressFill');
    const analysisTime = document.getElementById('analysisTime');
    const confidenceValue = document.getElementById('confidenceValue');

    // Enable Buttons
    btn.disabled = false;
    btn.innerHTML = '<i class="fas fa-redo"></i> Start New Scan';
    msg.innerText = "Scan Complete - Report Ready";
    msg.style.color = "#22c55e";
    statusDot.style.background = "#22c55e";
    downloadBtn.style.display = 'flex';
    
    // Remove progress animation
    progressFill.style.animation = "none";
    
    // Set analysis timestamp and confidence
    analysisTime.innerText = getCurrentTime();
    confidenceValue.innerText = "92%"; // Simulated confidence value

    // Use the final smoothed values for the report display if available, otherwise raw
    const finalBpm = bpmBuffer.length > 0 ? getSmoothedValue(bpmBuffer, data.bpm) : data.bpm;
    
    // Show Final BP
    document.getElementById('bp').innerText = `${data.bp_sys}/${data.bp_dia}`;

    // Frontend Analysis Logic (Visual Feedback)
    let advice = "Vitals recorded successfully. ";
    let isNormal = true;
    let confidence = 92;

    if (finalBpm > 100) { 
        advice += "Heart rate is elevated. "; 
        isNormal = false;
        confidence -= 10;
    } else if (finalBpm < 60) {
        advice += "Heart rate is lower than average. ";
        isNormal = false;
        confidence -= 8;
    }
    
    if (data.bp_sys > 130) { 
        advice += "Blood pressure shows signs of hypertension. "; 
        isNormal = false;
        confidence -= 15;
    } else if (data.bp_sys < 90) {
        advice += "Blood pressure is lower than average. ";
        isNormal = false;
        confidence -= 8;
    }
    
    if (data.spo2 < 95) { 
        advice += "Oxygen levels are slightly low. "; 
        isNormal = false;
        confidence -= 12;
    }
    
    if (isNormal) {
        advice += "All metrics appear within normal ranges.";
        adviceBox.style.borderLeftColor = "#22c55e"; // Green border
        confidence += 5;
    } else {
        advice += "Please consult with a healthcare professional for detailed analysis.";
        adviceBox.style.borderLeftColor = "#f59e0b"; // Amber border for warnings
    }

    // Update confidence display
    confidenceValue.innerText = Math.max(70, Math.min(99, confidence)) + "%";
    adviceText.innerText = advice;
    adviceBox.style.display = 'block';

    // Add completion animation
    adviceBox.style.animation = "fadeInUp 0.6s ease-out";
}

// Utility functions for time display
function updateCurrentTime() {
    const now = new Date();
    const timeString = now.toLocaleTimeString('en-US', { 
        hour: '2-digit', 
        minute: '2-digit',
        hour12: true 
    });
    document.getElementById('currentTime').innerText = timeString;
}

function getCurrentTime() {
    const now = new Date();
    return now.toLocaleTimeString('en-US', { 
        hour: '2-digit', 
        minute: '2-digit',
        hour12: true 
    });
}

// Initialize time display when page loads
document.addEventListener('DOMContentLoaded', function() {
    updateCurrentTime();
    // Update time every minute
    setInterval(updateCurrentTime, 60000);
});

// Add CSS animations dynamically
const style = document.createElement('style');
style.textContent = `
    @keyframes progressPulse {
        0% { opacity: 1; }
        50% { opacity: 0.7; }
        100% { opacity: 1; }
    }
    
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(20px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    .fa-spin {
        animation: fa-spin 1s infinite linear;
    }
    
    @keyframes fa-spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }
`;
document.head.appendChild(style);