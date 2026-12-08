let donutChartInst = null;
let lineChartInst = null;

export function initCharts() {
    const donutCtx = document.getElementById('donutChart').getContext('2d');
    donutChartInst = new Chart(donutCtx, {
        type: 'doughnut',
        data: {
            labels: ['Свіжі', 'Зіпсовані'],
            datasets: [{
                data: [0, 0],
                backgroundColor: ['#38a169', '#e53e3e'],
                borderWidth: 0,
                cutout: '75%'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false }, tooltip: { enabled: false } }
        }
    });

    const lineCtx = document.getElementById('lineChart').getContext('2d');
    lineChartInst = new Chart(lineCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                {
                    label: 'Загалом',
                    data: [],
                    borderColor: '#3182ce',
                    backgroundColor: 'rgba(49, 130, 206, 0.05)',
                    borderWidth: 2,
                    tension: 0.4
                },
                {
                    label: 'Свіжі',
                    data: [],
                    borderColor: '#38a169',
                    backgroundColor: 'rgba(56, 161, 105, 0.05)',
                    borderWidth: 2,
                    tension: 0.4
                },
                {
                    label: 'Зіпсовані',
                    data: [],
                    borderColor: '#e53e3e',
                    backgroundColor: 'rgba(229, 62, 62, 0.05)',
                    borderWidth: 2,
                    tension: 0.4
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { 
                legend: { 
                    display: true, 
                    position: 'top',
                    labels: { boxWidth: 12, font: { size: 11 } }
                } 
            },
            scales: {
                y: { beginAtZero: true, grid: { color: '#f0f0f0' }, border: { display: false } },
                x: { grid: { display: false }, border: { display: false } }
            }
        }
    });
}

export function updateUI(stats) {
    if (!stats) return;
    const total = parseInt(stats.total) || 0;
    const fresh = parseInt(stats.fresh) || 0;
    const rotten = parseInt(stats.rotten) || 0;

    const freshPct = total > 0 ? Math.round((fresh/total)*100) : 0;
    const rottenPct = total > 0 ? Math.round((rotten/total)*100) : 0;

    document.getElementById('stat-total').innerText = total;
    document.getElementById('stat-fresh').innerText = fresh;
    document.getElementById('stat-rotten').innerText = rotten;
    
    document.getElementById('pct-fresh').innerText = `${freshPct}%`;
    document.getElementById('pct-rotten').innerText = `${rottenPct}%`;

    document.getElementById('leg-fresh').innerText = `${fresh} шт. (${freshPct}%)`;
    document.getElementById('leg-rotten').innerText = `${rotten} шт. (${rottenPct}%)`;

    document.getElementById('donut-center-text').innerHTML = `${freshPct}%<br><small>свіжих фруктів</small>`;

    if (donutChartInst) {
        donutChartInst.data.datasets[0].data = [fresh, rotten];
        donutChartInst.update();
    }
}

export function updateLineChart(historyData, period) {
    if (!lineChartInst || !Array.isArray(historyData)) return;

    const labels = historyData.map(item => item.label);
    const totals = historyData.map(item => parseInt(item.total) || 0);
    const freshs = historyData.map(item => parseInt(item.fresh) || 0);
    const rottens = historyData.map(item => parseInt(item.rotten) || 0);

    const totalSum = totals.reduce((a, b) => a + b, 0);
    
    let periodText = 'За добу';
    if (period === 'hour') periodText = 'За поточну годину';
    else if (period === 'week') periodText = 'За останні 7 днів';

    document.getElementById('chart-subtitle').innerText = `${periodText} | Всього: ${totalSum} шт.`;

    lineChartInst.data.labels = labels;
    lineChartInst.data.datasets[0].data = totals;
    lineChartInst.data.datasets[1].data = freshs;
    lineChartInst.data.datasets[2].data = rottens;
    lineChartInst.update();
}

export function updateDetectionStatus(status) {
    const badgeEl = document.getElementById('current-detection-badge');
    if (!badgeEl) return;

    if (status === 'fresh') {
        badgeEl.innerText = "Свіже";
        badgeEl.className = "badge success"; 
    } else if (status === 'rotten') {
        badgeEl.innerText = "Зіпсоване";
        badgeEl.className = "badge danger"; 
    } else {
        badgeEl.innerText = "Об'єкт не виявлено";
        badgeEl.className = "badge secondary"; 
    }
}