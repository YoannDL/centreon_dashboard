const API_BASE_URL = window.location.origin;

document.addEventListener('DOMContentLoaded', () => {
    fetchData();
    document.getElementById('prev-page').addEventListener('click', () => changePage(-1));
    document.getElementById('next-page').addEventListener('click', () => changePage(1));
});

let currentPage = 1;
const itemsPerPage = 10;

async function fetchData(searchQuery = '') {
    document.getElementById('loading-spinner').style.display = 'block';
    try {
        const response = await fetch(`${API_BASE_URL}/downtimes?search=${searchQuery}`);
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const data = await response.json();

        // Ensure data.result exists and is an array
        if (!data || !Array.isArray(data.result)) {
            throw new Error('Invalid data format received from the API');
        }

        populateTable(data.result);
        updateOverview(data.result);
        createCharts(data.result);
    } catch (error) {
        console.error('Error fetching data:', error);
        displayError('Failed to fetch or process data. Please try again later.');
    } finally {
        document.getElementById('loading-spinner').style.display = 'none';
    }
}

function populateTable(data) {
    const tableBody = document.querySelector('#downtime-table tbody');
    tableBody.innerHTML = '';
    const paginatedData = data.slice((currentPage - 1) * itemsPerPage, currentPage * itemsPerPage);

    if (paginatedData.length === 0) {
        tableBody.innerHTML = `<tr><td colspan="10" style="text-align: center;">No downtimes available</td></tr>`;
        return;
    }

    paginatedData.forEach(downtime => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${downtime.id}</td>
            <td>${downtime.entry_time}</td>
            <td>${downtime.comment}</td>
            <td>${downtime.duration}</td>
            <td>${downtime.start_time}</td>
            <td>${downtime.end_time}</td>
            <td>${downtime.host.name}</td>
            <td>${downtime.host.address}</td>
            <td>${downtime.is_cancelled}</td>
            <td>${downtime.is_fixed}</td>
        `;
        tableBody.appendChild(row);
    });

    document.getElementById('prev-page').disabled = currentPage === 1;
    document.getElementById('next-page').disabled = currentPage * itemsPerPage >= data.length;
    document.getElementById('current-page').textContent = `Page ${currentPage}`;
}

function updateOverview(data) {
    const totalDowntimes = data.length || 0;
    const downtimesOver10 = data.filter(d => d.duration > 600).length || 0;

    document.getElementById('total-downtimes').textContent = totalDowntimes;
    document.getElementById('downtimes-over-10').textContent = downtimesOver10;
}

function createCharts(data) {
    if (!data || data.length === 0) {
        displayError('No data available to generate charts.');
        return;
    }

    const alertsOver10 = data.filter(d => d.duration > 600);

    const alertsByHour = Array(24).fill(0);
    alertsOver10.forEach(alert => {
        const hour = new Date(alert.start_time).getHours();
        alertsByHour[hour]++;
    });

    const alertsByDay = {};
    alertsOver10.forEach(alert => {
        const day = new Date(alert.start_time).toISOString().split('T')[0];
        alertsByDay[day] = (alertsByDay[day] || 0) + 1;
    });

    const days = Object.keys(alertsByDay);
    const alertsPerDay = Object.values(alertsByDay);

    const colors = 'rgba(75, 192, 192, 0.6)';

    new Chart(document.getElementById('alerts-per-hour-chart'), {
        type: 'bar',
        data: {
            labels: [...Array(24).keys()].map(h => `${h}:00`),
            datasets: [{ label: 'Alerts > 10 Minutes', data: alertsByHour, backgroundColor: colors }]
        },
        options: { responsive: true, scales: { y: { beginAtZero: true } } }
    });

    new Chart(document.getElementById('alerts-per-day-chart'), {
        type: 'line',
        data: {
            labels: days,
            datasets: [{ label: 'Alerts > 10 Minutes', data: alertsPerDay, borderColor: colors, tension: 0.3 }]
        },
        options: { responsive: true, scales: { y: { beginAtZero: true } } }
    });
}

function displayError(message) {
    const errorContainer = document.createElement('div');
    errorContainer.className = 'alert alert-danger';
    errorContainer.textContent = message;
    document.querySelector('.container').prepend(errorContainer);

    setTimeout(() => {
        errorContainer.remove();
    }, 5000);
}

function changePage(direction) {
    currentPage += direction;
    fetchData();
}
