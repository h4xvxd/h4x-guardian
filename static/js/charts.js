/**
 * Chart.js configurations for CheatGuard AI
 */

// Chart.js defaults
Chart.defaults.color = 'rgba(255, 255, 255, 0.7)';
Chart.defaults.borderColor = 'rgba(255, 255, 255, 0.1)';
Chart.defaults.font.family = 'Inter, sans-serif';

// Color palette
const chartColors = {
    phone: 'rgba(239, 68, 68, 0.8)',
    posture: 'rgba(249, 115, 22, 0.8)',
    position: 'rgba(236, 72, 153, 0.8)',
    document: 'rgba(234, 179, 8, 0.8)',
    primary: 'rgba(99, 102, 241, 0.8)',
    secondary: 'rgba(139, 92, 246, 0.8)'
};

const chartColorsBg = {
    phone: 'rgba(239, 68, 68, 0.2)',
    posture: 'rgba(249, 115, 22, 0.2)',
    position: 'rgba(236, 72, 153, 0.2)',
    document: 'rgba(234, 179, 8, 0.2)'
};

/**
 * Initialize dashboard charts
 */
function initDashboardCharts() {
    // Fetch statistics
    fetch('/api/statistics/')
        .then(response => response.json())
        .then(data => {
            createTypeChart(data.type_distribution);
            createDailyChart(data.daily_detections);
        })
        .catch(error => {
            console.log('Using placeholder data for charts');
            // Use placeholder if API fails
            createTypeChart({
                labels: ['Phone', 'Posture', 'Position', 'Document'],
                data: [0, 0, 0, 0]
            });
            createDailyChart({
                labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
                data: [0, 0, 0, 0, 0, 0, 0]
            });
        });
}

/**
 * Create detection type distribution chart (Doughnut)
 */
function createTypeChart(data) {
    const ctx = document.getElementById('typeChart');
    if (!ctx) return;

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: data.labels,
            datasets: [{
                data: data.data,
                backgroundColor: [
                    chartColors.phone,
                    chartColors.posture,
                    chartColors.position,
                    chartColors.document
                ],
                borderWidth: 0,
                hoverOffset: 10
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '65%',
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        usePointStyle: true,
                        padding: 20,
                        font: { size: 12 }
                    }
                },
                tooltip: {
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    titleFont: { size: 14 },
                    bodyFont: { size: 13 },
                    padding: 12,
                    cornerRadius: 8
                }
            },
            animation: {
                animateRotate: true,
                animateScale: true
            }
        }
    });
}

/**
 * Create daily detections chart (Bar)
 */
function createDailyChart(data) {
    const ctx = document.getElementById('dailyChart');
    if (!ctx) return;

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.labels,
            datasets: [{
                label: 'Detections',
                data: data.data,
                backgroundColor: chartColors.primary,
                borderRadius: 8,
                borderSkipped: false
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    titleFont: { size: 14 },
                    bodyFont: { size: 13 },
                    padding: 12,
                    cornerRadius: 8
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { font: { size: 11 } }
                },
                y: {
                    beginAtZero: true,
                    grid: { color: 'rgba(255, 255, 255, 0.05)' },
                    ticks: {
                        font: { size: 11 },
                        stepSize: 1
                    }
                }
            },
            animation: {
                duration: 1000,
                easing: 'easeOutQuart'
            }
        }
    });
}

/**
 * Create live detection chart (Real-time line chart)
 */
function createLiveChart() {
    const ctx = document.getElementById('liveChart');
    if (!ctx) return null;

    return new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                {
                    label: 'Phone',
                    data: [],
                    borderColor: chartColors.phone,
                    backgroundColor: chartColorsBg.phone,
                    fill: true,
                    tension: 0.4
                },
                {
                    label: 'Posture',
                    data: [],
                    borderColor: chartColors.posture,
                    backgroundColor: chartColorsBg.posture,
                    fill: true,
                    tension: 0.4
                },
                {
                    label: 'Position',
                    data: [],
                    borderColor: chartColors.position,
                    backgroundColor: chartColorsBg.position,
                    fill: true,
                    tension: 0.4
                },
                {
                    label: 'Document',
                    data: [],
                    borderColor: chartColors.document,
                    backgroundColor: chartColorsBg.document,
                    fill: true,
                    tension: 0.4
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        usePointStyle: true,
                        padding: 15,
                        font: { size: 10 }
                    }
                }
            },
            scales: {
                x: {
                    display: false
                },
                y: {
                    beginAtZero: true,
                    grid: { color: 'rgba(255, 255, 255, 0.05)' },
                    ticks: { stepSize: 1 }
                }
            },
            animation: { duration: 0 },
            elements: {
                point: { radius: 0 },
                line: { borderWidth: 2 }
            }
        }
    });
}

/**
 * Update live chart with new data
 */
function updateLiveChart(chart, detections) {
    if (!chart) return;

    const now = new Date().toLocaleTimeString();

    // Count by type
    const counts = { phone: 0, posture: 0, position: 0, document: 0 };
    detections.forEach(d => {
        if (counts.hasOwnProperty(d.type)) {
            counts[d.type]++;
        }
    });

    // Add new data points
    chart.data.labels.push(now);
    chart.data.datasets[0].data.push(counts.phone);
    chart.data.datasets[1].data.push(counts.posture);
    chart.data.datasets[2].data.push(counts.position);
    chart.data.datasets[3].data.push(counts.document);

    // Keep only last 30 points
    if (chart.data.labels.length > 30) {
        chart.data.labels.shift();
        chart.data.datasets.forEach(dataset => dataset.data.shift());
    }

    chart.update('none');
}
