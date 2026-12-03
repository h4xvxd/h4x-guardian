/**
 * Live detection functionality for CheatGuard AI
 */

class LiveDetection {
    constructor() {
        this.video = document.getElementById('webcamVideo');
        this.canvas = document.getElementById('outputCanvas');
        this.processedFrame = document.getElementById('processedFrame');
        this.placeholder = document.getElementById('feedPlaceholder');
        this.startBtn = document.getElementById('startBtn');
        this.stopBtn = document.getElementById('stopBtn');
        this.alertsList = document.getElementById('alertsList');
        this.noAlerts = document.getElementById('noAlerts');
        this.sessionStatus = document.getElementById('sessionStatus');

        this.isRunning = false;
        this.stream = null;
        this.frameInterval = null;
        this.chart = null;

        // Statistics
        this.stats = {
            total: 0,
            phone: 0,
            posture: 0,
            position: 0,
            document: 0
        };

        this.init();
    }

    init() {
        if (this.startBtn) {
            this.startBtn.addEventListener('click', () => this.start());
        }
        if (this.stopBtn) {
            this.stopBtn.addEventListener('click', () => this.stop());
        }

        // Initialize chart
        if (typeof createLiveChart === 'function') {
            this.chart = createLiveChart();
        }
    }

    async start() {
        try {
            // Request webcam access
            this.stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                    facingMode: 'user'
                }
            });

            // Set up video
            this.video.srcObject = this.stream;
            this.video.style.display = 'block';
            this.processedFrame.style.display = 'block';
            this.placeholder.style.display = 'none';

            // Start session on server
            await fetch('/api/live/start/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });

            // Update UI
            this.startBtn.style.display = 'none';
            this.stopBtn.style.display = 'inline-flex';
            this.sessionStatus.style.display = 'inline-flex';

            this.isRunning = true;

            // Reset stats
            this.stats = { total: 0, phone: 0, posture: 0, position: 0, document: 0 };
            this.updateStatsDisplay();

            // Start processing frames
            await this.video.play();
            this.processFrames();

        } catch (error) {
            console.error('Error starting webcam:', error);
            alert('Could not access webcam. Please ensure camera permissions are granted.');
        }
    }

    async stop() {
        this.isRunning = false;

        if (this.frameInterval) {
            clearInterval(this.frameInterval);
            this.frameInterval = null;
        }

        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.stream = null;
        }

        // Stop session on server
        await fetch('/api/live/stop/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });

        // Update UI
        this.video.style.display = 'none';
        this.processedFrame.style.display = 'none';
        this.placeholder.style.display = 'flex';
        this.startBtn.style.display = 'inline-flex';
        this.stopBtn.style.display = 'none';
        this.sessionStatus.style.display = 'none';
    }

    processFrames() {
        // Process every 200ms (5 FPS)
        this.frameInterval = setInterval(() => {
            if (!this.isRunning) return;
            this.captureAndProcess();
        }, 200);
    }

    async captureAndProcess() {
        try {
            // Draw video to canvas
            const ctx = this.canvas.getContext('2d');
            this.canvas.width = this.video.videoWidth;
            this.canvas.height = this.video.videoHeight;
            ctx.drawImage(this.video, 0, 0);

            // Get frame as base64
            const frameData = this.canvas.toDataURL('image/jpeg', 0.7);

            // Send to server for processing
            const response = await fetch('/api/live/frame/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ frame: frameData })
            });

            const result = await response.json();

            if (result.success) {
                // Display processed frame
                this.processedFrame.src = result.annotated_frame;
                this.video.style.display = 'none';

                // Handle detections
                if (result.detections && result.detections.length > 0) {
                    this.handleDetections(result.detections);
                }

                // Update chart
                if (this.chart && typeof updateLiveChart === 'function') {
                    updateLiveChart(this.chart, result.detections || []);
                }
            }

        } catch (error) {
            console.error('Frame processing error:', error);
        }
    }

    handleDetections(detections) {
        detections.forEach(det => {
            // Update stats
            this.stats.total++;
            if (this.stats.hasOwnProperty(det.type)) {
                this.stats[det.type]++;
            }

            // Add alert
            this.addAlert(det);

            // Play sound (optional)
            this.playAlertSound(det.type);
        });

        this.updateStatsDisplay();
    }

    addAlert(detection) {
        // Hide empty state
        if (this.noAlerts) {
            this.noAlerts.style.display = 'none';
        }

        const icons = {
            phone: '📱',
            posture: '🪑',
            position: '🚶',
            document: '📄'
        };

        const titles = {
            phone: 'Phone Usage Detected',
            posture: 'Wrong Posture Detected',
            position: 'Left Position Detected',
            document: 'Document Passing Detected'
        };

        const alertHtml = `
            <div class="alert-item ${detection.type}">
                <div class="alert-icon">${icons[detection.type] || '⚠️'}</div>
                <div class="alert-content">
                    <div class="alert-title">${titles[detection.type] || detection.type}</div>
                    <div class="alert-time">${new Date().toLocaleTimeString()}</div>
                </div>
                <div class="alert-confidence">${(detection.confidence * 100).toFixed(0)}%</div>
            </div>
        `;

        this.alertsList.insertAdjacentHTML('afterbegin', alertHtml);

        // Keep only last 50 alerts
        const alerts = this.alertsList.querySelectorAll('.alert-item');
        if (alerts.length > 50) {
            alerts[alerts.length - 1].remove();
        }
    }

    updateStatsDisplay() {
        document.getElementById('liveTotal').textContent = this.stats.total;
        document.getElementById('livePhone').textContent = this.stats.phone;
        document.getElementById('livePosture').textContent = this.stats.posture;
        document.getElementById('livePosition').textContent = this.stats.position;
    }

    playAlertSound(type) {
        // Simple beep using Web Audio API
        try {
            const audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const oscillator = audioContext.createOscillator();
            const gainNode = audioContext.createGain();

            oscillator.connect(gainNode);
            gainNode.connect(audioContext.destination);

            const frequencies = {
                phone: 800,
                posture: 600,
                position: 500,
                document: 700
            };

            oscillator.frequency.value = frequencies[type] || 600;
            oscillator.type = 'sine';
            gainNode.gain.value = 0.1;

            oscillator.start();
            oscillator.stop(audioContext.currentTime + 0.1);
        } catch (e) {
            // Audio not supported
        }
    }
}

// Clear alerts function
function clearAlerts() {
    const alertsList = document.getElementById('alertsList');
    const noAlerts = document.getElementById('noAlerts');

    alertsList.innerHTML = '';
    alertsList.appendChild(noAlerts);
    noAlerts.style.display = 'block';
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function () {
    if (document.getElementById('webcamVideo')) {
        window.liveDetection = new LiveDetection();
    }
});
