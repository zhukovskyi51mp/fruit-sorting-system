import { fetchFruits, setActiveFruit, uploadNewFruit, deleteFruit, fetchCurrentStats, fetchHistoryStats, fetchSystemStatus, sendCommand } from './api.js';
import { initCharts, updateUI, updateLineChart, updateDetectionStatus } from './ui.js';

let systemActive = true;
let currentPeriod = 'day';
let donutPeriod = 'day';
let currentFruitId = 1;

async function refreshData() {
    const stats = await fetchCurrentStats(donutPeriod, currentFruitId);
    updateUI(stats);

    const history = await fetchHistoryStats(currentPeriod, currentFruitId);
    updateLineChart(history, currentPeriod);

    const status = await fetchSystemStatus();
    updateDetectionStatus(status);
}

async function loadFruitList() {
    const select = document.getElementById('fruit-select');
    if (!select) return;
    
    const fruits = await fetchFruits();
    select.innerHTML = '';
    
    fruits.forEach(fruit => {
        const opt = document.createElement('option');
        opt.value = fruit.id;
        opt.innerText = fruit.name;
        select.appendChild(opt);
    });

    if (fruits.length > 0) {
        const exists = fruits.some(f => f.id === currentFruitId);
        if (!exists) {
            currentFruitId = fruits[0].id;
        }
        select.value = currentFruitId;
        await setActiveFruit(currentFruitId);
    } else {
        currentFruitId = null;
    }
    await refreshData();
}

function setupControls() {
    const btnStart = document.getElementById('btn-start');
    const btnStop = document.getElementById('btn-stop');
    const statusText = document.getElementById('system-status-text');
    const periodSelect = document.getElementById('period-select');
    const donutPeriodSelect = document.getElementById('donut-period-select');
    const cameraSelect = document.getElementById('camera-select');
    const videoFeed = document.getElementById('video-feed');
    const fruitSelect = document.getElementById('fruit-select');

    const modal = document.getElementById('fruit-modal');
    const openModalBtn = document.getElementById('open-modal-btn');
    const closeModalBtn = document.getElementById('close-modal-btn');
    const addFruitForm = document.getElementById('add-fruit-form');
    const deleteFruitBtn = document.getElementById('delete-fruit-btn');

    openModalBtn.addEventListener('click', () => modal.style.display = 'flex');
    closeModalBtn.addEventListener('click', () => modal.style.display = 'none');

    deleteFruitBtn.addEventListener('click', async () => {
        if (!currentFruitId) {
            alert("Немає вибраного фрукта для видалення.");
            return;
        }

        const fruitName = fruitSelect.options[fruitSelect.selectedIndex]?.text || "цього фрукта";
        if (confirm(`Ви впевнені, що хочете видалити "${fruitName}"? Це каскадно видалить всю пов'язану статистику та моделі з диску!`)) {
            const res = await deleteFruit(currentFruitId);
            if (res && res.status === 'success') {
                await loadFruitList();
            } else {
                alert("Помилка під час видалення фрукта.");
            }
        }
    });

    addFruitForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const formData = new FormData();
        formData.append('name', document.getElementById('modal-name').value);
        formData.append('description', document.getElementById('modal-desc').value);
        formData.append('detector_file', document.getElementById('modal-detector').files[0]);
        formData.append('classifier_file', document.getElementById('modal-classifier').files[0]);

        const res = await uploadNewFruit(formData);
        if (res && res.status === 'success') {
            modal.style.display = 'none';
            addFruitForm.reset();
            currentFruitId = res.id; // Робимо новостворений фрукт активним
            await loadFruitList();
        } else {
            alert('Помилка при завантаженні моделей');
        }
    });

    fruitSelect.addEventListener('change', async (e) => {
        currentFruitId = parseInt(e.target.value);
        await setActiveFruit(currentFruitId);
        await refreshData();
    });

    btnStart.addEventListener('click', async () => {
        await sendCommand('start');
        systemActive = true;
        statusText.innerText = '● Сортування активне';
        statusText.className = 'status-indicator success';
    });

    btnStop.addEventListener('click', async () => {
        await sendCommand('stop');
        systemActive = false;
        statusText.innerText = '● Зупинено';
        statusText.className = 'status-indicator danger';
        updateDetectionStatus('none');
    });

    periodSelect.addEventListener('change', async (e) => {
        currentPeriod = e.target.value;
        const history = await fetchHistoryStats(currentPeriod, currentFruitId);
        updateLineChart(history, currentPeriod);
    });

    donutPeriodSelect.addEventListener('change', async (e) => {
        donutPeriod = e.target.value;
        const stats = await fetchCurrentStats(donutPeriod, currentFruitId);
        updateUI(stats);
    });

    cameraSelect.addEventListener('change', (e) => {
        const camId = e.target.value;
        videoFeed.src = `http://localhost:8000/api/video_feed?cam=${camId}`;
    });
}

async function init() {
    initCharts();
    setupControls();
    await loadFruitList();
    setInterval(refreshData, 1000);
}

document.addEventListener('DOMContentLoaded', init);