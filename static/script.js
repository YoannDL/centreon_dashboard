const API_BASE_URL = window.location.origin;

document.addEventListener('DOMContentLoaded', () => {
    fetchData();
    loadFilters();

    // Event Listeners
    document.getElementById('prev-page').addEventListener('click', () => changePage(-1));
    document.getElementById('next-page').addEventListener('click', () => changePage(1));
    document.getElementById('host-filter').addEventListener('change', fetchData);
    document.getElementById('search').addEventListener('input', debounce(fetchData, 300));
    document.getElementById('export-btn').addEventListener('click', exportToCSV);
    document.getElementById('theme-toggle').addEventListener('click', toggleDarkMode);

    // Add event listeners for state checkboxes
    document.querySelectorAll('#state-filter-container .form-check-input').forEach(checkbox => {
        checkbox.addEventListener('change', () => {
            if (checkbox.id === 'state-select-all') {
                toggleSelectAllStates(checkbox.checked);
            }
            fetchData();
        });
    });

    // Apply saved theme on load
    applySavedTheme();
});

let currentPage = 1;
const itemsPerPage = 10;

async function fetchData() {
    try {
        const hostFilter = document.getElementById('host-filter').value;
        const stateFilter = Array.from(document.querySelectorAll('#state-filter-container .form-check-input:checked'))
            .filter(checkbox => checkbox.id !== 'state-select-all') // Exclude the "Select All" checkbox
            .map(checkbox => checkbox.value); // Get values of checked checkboxes

        const searchQuery = document.getElementById('search').value;

        const response = await fetch(
            `${API_BASE_URL}/services?host=${hostFilter}&states=${stateFilter.join(',')}&search=${searchQuery}&page=${currentPage}&limit=${itemsPerPage}`
        );

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();
        console.log('Fetched Data:', data); // Debugging

        populateTable(data.result);
        updateOverview(data.result);
        updatePagination(data.meta);
    } catch (error) {
        console.error('Error fetching data:', error);
    }
}

function toggleSelectAllStates(isChecked) {
    document.querySelectorAll('#state-filter-container .form-check-input').forEach(checkbox => {
        if (checkbox.id !== 'state-select-all') {
            checkbox.checked = isChecked;
        }
    });
}

function populateTable(data) {
    const tableBody = document.querySelector('#service-table tbody');
    tableBody.innerHTML = ''; // Clear the table

    if (!data || data.length === 0) {
        tableBody.innerHTML = `<tr><td colspan="6" style="text-align: center;">No services available</td></tr>`;
        return;
    }

    data.forEach(service => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${service.host.name}</td>
            <td>${service.service.display_name}</td>
            <td><span class="badge bg-${getStateBadgeClass(service.service.state)}">${service.service.state}</span></td>
            <td>${service.service.output}</td>
            <td>${service.service.duration}</td>
            <td><button class="btn btn-sm btn-info" onclick="showDetails(${service.id})">View Details</button></td>
        `;
        tableBody.appendChild(row);
    });
}

function updateOverview(data) {
    const totalServices = data.length;
    const criticalServices = data.filter(d => d.service.state === 'CRITICAL').length;
    const criticalWarningOver10 = data.filter(d => {
        const duration = parseDuration(d.service.duration);
        return (d.service.state === 'CRITICAL' || d.service.state === 'WARNING') && duration > 10;
    }).length;
    const criticalOver15 = data.filter(d => {
        const duration = parseDuration(d.service.duration);
        return d.service.state === 'CRITICAL' && duration > 15;
    }).length;

    document.getElementById('total-services').textContent = totalServices;
    document.getElementById('critical-services').textContent = criticalServices;
    document.getElementById('critical-warning-over-10').textContent = criticalWarningOver10;
    document.getElementById('critical-over-15').textContent = criticalOver15;

    const alertBanner = document.getElementById('alert-banner');
    if (criticalOver15 > 0) {
        alertBanner.textContent = `${criticalOver15} services are CRITICAL for more than 15 minutes!`;
        alertBanner.classList.remove('d-none');
    } else {
        alertBanner.classList.add('d-none');
    }
}

function loadFilters() {
    fetch(`${API_BASE_URL}/services`)
        .then(response => response.json())
        .then(data => {
            const uniqueHosts = [...new Set(data.result.map(service => service.host.name))];
            const hostFilter = document.getElementById('host-filter');
            hostFilter.innerHTML = '<option value="">Filter by Host</option>';
            uniqueHosts.forEach(host => {
                const option = document.createElement('option');
                option.value = host;
                option.textContent = host;
                hostFilter.appendChild(option);
            });
        })
        .catch(error => console.error('Error loading filters:', error));
}

function updatePagination(meta) {
    document.getElementById('prev-page').disabled = currentPage === 1;
    document.getElementById('next-page').disabled = currentPage * itemsPerPage >= meta.total;
    document.getElementById('current-page').textContent = `Page ${meta.page}`;
}

function getStateBadgeClass(state) {
    switch (state) {
        case 'CRITICAL':
            return 'danger';
        case 'WARNING':
            return 'warning';
        case 'OK':
            return 'success';
        default:
            return 'secondary';
    }
}

function parseDuration(duration) {
    const [hours, minutes, seconds] = duration.split(':').map(Number);
    return hours * 60 + minutes + (seconds || 0) / 60;
}

function debounce(func, delay) {
    let timeout;
    return (...args) => {
        clearTimeout(timeout);
        timeout = setTimeout(() => func(...args), delay);
    };
}

function changePage(direction) {
    currentPage += direction;
    fetchData();
}

function showDetails(id) {
    fetch(`${API_BASE_URL}/services/${id}`)
        .then(response => response.json())
        .then(data => {
            const modalContent = document.getElementById('details-content');
            modalContent.innerHTML = `
                <p><strong>Host Name:</strong> ${data.host.name}</p>
                <p><strong>Service Name:</strong> ${data.service.display_name}</p>
                <p><strong>Status:</strong> ${data.service.state}</p>
                <p><strong>Output:</strong> ${data.service.output}</p>
                <p><strong>Duration:</strong> ${data.service.duration}</p>
                <p><strong>Address:</strong> ${data.host.address}</p>
            `;
            const modal = new bootstrap.Modal(document.getElementById('details-modal'));
            modal.show();
        })
        .catch(error => console.error('Error fetching service details:', error));
}

function exportToCSV() {
    fetch(`${API_BASE_URL}/services?page=${currentPage}&limit=${itemsPerPage}`)
        .then(response => response.json())
        .then(data => {
            const rows = data.result.map(service => [
                service.host.name,
                service.service.display_name,
                service.service.state,
                service.service.output,
                service.service.duration,
            ]);
            const csvContent = [
                ['Host Name', 'Service Name', 'Status', 'Output', 'Duration'],
                ...rows
            ].map(e => e.join(',')).join('\n');

            const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
            const link = document.createElement('a');
            link.href = URL.createObjectURL(blob);
            link.download = 'services.csv';
            link.click();
        })
        .catch(error => console.error('Error exporting to CSV:', error));
}

function toggleDarkMode() {
    document.body.classList.toggle('dark-mode');
    const themeToggle = document.getElementById('theme-toggle');
    themeToggle.textContent = document.body.classList.contains('dark-mode') ? 'Light Mode' : 'Dark Mode';

    // Persist the theme in localStorage
    localStorage.setItem('theme', document.body.classList.contains('dark-mode') ? 'dark' : 'light');
}

function applySavedTheme() {
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme === 'dark') {
        document.body.classList.add('dark-mode');
        document.getElementById('theme-toggle').textContent = 'Light Mode';
    }
}
