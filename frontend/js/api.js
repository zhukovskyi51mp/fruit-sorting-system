const API_BASE = 'http://localhost:8000/api';

export async function fetchFruits() {
    try {
        const response = await fetch(`${API_BASE}/fruits`);
        return await response.json();
    } catch (e) {
        return [];
    }
}

export async function setActiveFruit(fruitId) {
    try {
        await fetch(`${API_BASE}/fruits/active`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ fruit_id: fruitId })
        });
    } catch (e) {
        console.error("Помилка зміни активного фрукта", e);
    }
}

export async function uploadNewFruit(formData) {
    try {
        const response = await fetch(`${API_BASE}/fruits/upload`, {
            method: 'POST',
            body: formData
        });
        return await response.json();
    } catch (e) {
        console.error("Помилка завантаження моделі", e);
        return null;
    }
}

export async function deleteFruit(fruitId) {
    try {
        const response = await fetch(`${API_BASE}/fruits/delete/${fruitId}`, {
            method: 'DELETE'
        });
        return await response.json();
    } catch (e) {
        console.error("Помилка видалення фрукта", e);
        return null;
    }
}

export async function fetchCurrentStats(period = 'day', fruitId = 1) {
    try {
        const response = await fetch(`${API_BASE}/stats/today?period=${period}&fruit_id=${fruitId}`);
        return await response.json();
    } catch (e) {
        return null;
    }
}

export async function fetchHistoryStats(period = 'day', fruitId = 1) {
    try {
        const response = await fetch(`${API_BASE}/stats/history?period=${period}&fruit_id=${fruitId}`);
        return await response.json();
    } catch (e) {
        return [];
    }
}

export async function fetchSystemStatus() {
    try {
        const response = await fetch(`${API_BASE}/status`);
        const data = await response.json();
        return data.status;
    } catch (e) {
        return "none";
    }
}

export async function sendCommand(command) {
    try {
        const response = await fetch(`${API_BASE}/control/${command}`, { method: 'POST' });
        return await response.json();
    } catch (e) {
        return null;
    }
}