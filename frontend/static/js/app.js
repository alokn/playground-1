// API Base URL
const API_BASE = '/api';

// Global state
let currentPeriod = 'month';
let categoryChart = null;
let timeChart = null;

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
    loadAnalytics();
    loadTransactions();
    loadUploadHistory();
});

// Event Listeners
function initializeEventListeners() {
    // Upload button
    document.getElementById('uploadBtn').addEventListener('click', uploadFile);

    // Period buttons
    document.querySelectorAll('.period-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.period-btn').forEach(b => b.classList.remove('active'));
            e.target.classList.add('active');
            currentPeriod = e.target.dataset.period;
            loadAnalytics();
        });
    });
}

// Upload file
async function uploadFile() {
    const fileInput = document.getElementById('fileInput');
    const file = fileInput.files[0];
    const statusDiv = document.getElementById('uploadStatus');

    if (!file) {
        showStatus('Please select a file first', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('file', file);

    showStatus('Processing file...', 'processing');

    try {
        const response = await fetch(`${API_BASE}/upload`, {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (response.ok) {
            showStatus(`Successfully processed ${data.transactions_count} transactions!`, 'success');
            fileInput.value = '';
            // Reload data
            loadAnalytics();
            loadTransactions();
            loadUploadHistory();
        } else {
            showStatus(`Error: ${data.detail}`, 'error');
        }
    } catch (error) {
        showStatus(`Error: ${error.message}`, 'error');
    }
}

// Show status message
function showStatus(message, type) {
    const statusDiv = document.getElementById('uploadStatus');
    statusDiv.textContent = message;
    statusDiv.className = `status-message ${type}`;
}

// Load analytics
async function loadAnalytics() {
    try {
        const response = await fetch(`${API_BASE}/analytics?period=${currentPeriod}`);
        const data = await response.json();

        // Update summary cards
        document.getElementById('totalIncome').textContent = `$${data.total_income.toFixed(2)}`;
        document.getElementById('totalExpenses').textContent = `$${data.total_expenses.toFixed(2)}`;

        const netElement = document.getElementById('net');
        netElement.textContent = `$${Math.abs(data.net).toFixed(2)}`;
        netElement.className = `amount ${data.net >= 0 ? 'income' : 'expense'}`;

        // Update charts
        updateCategoryChart(data.by_category);
        updateTimeChart(data.by_period);
    } catch (error) {
        console.error('Error loading analytics:', error);
    }
}

// Update category chart
function updateCategoryChart(data) {
    const ctx = document.getElementById('categoryChart').getContext('2d');

    if (categoryChart) {
        categoryChart.destroy();
    }

    const colors = [
        '#667eea', '#764ba2', '#f093fb', '#4facfe',
        '#43e97b', '#fa709a', '#fee140', '#30cfd0',
        '#a8edea', '#fed6e3'
    ];

    categoryChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: data.map(d => d.category),
            datasets: [{
                data: data.map(d => d.total),
                backgroundColor: colors.slice(0, data.length),
                borderWidth: 2,
                borderColor: '#fff'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 15,
                        font: {
                            size: 12
                        }
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const label = context.label || '';
                            const value = context.parsed || 0;
                            return `${label}: $${value.toFixed(2)}`;
                        }
                    }
                }
            }
        }
    });
}

// Update time chart
function updateTimeChart(data) {
    const ctx = document.getElementById('timeChart').getContext('2d');

    if (timeChart) {
        timeChart.destroy();
    }

    timeChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.map(d => d.period),
            datasets: [
                {
                    label: 'Income',
                    data: data.map(d => d.income),
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16, 185, 129, 0.1)',
                    tension: 0.4,
                    fill: true
                },
                {
                    label: 'Expenses',
                    data: data.map(d => d.expenses),
                    borderColor: '#ef4444',
                    backgroundColor: 'rgba(239, 68, 68, 0.1)',
                    tension: 0.4,
                    fill: true
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 15,
                        font: {
                            size: 12
                        }
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const label = context.dataset.label || '';
                            const value = context.parsed.y || 0;
                            return `${label}: $${value.toFixed(2)}`;
                        }
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        callback: function(value) {
                            return '$' + value.toFixed(0);
                        }
                    }
                }
            }
        }
    });
}

// Load transactions
async function loadTransactions() {
    try {
        const response = await fetch(`${API_BASE}/transactions?limit=50`);
        const transactions = await response.json();

        const tbody = document.getElementById('transactionsBody');
        tbody.innerHTML = '';

        transactions.forEach(txn => {
            const row = document.createElement('tr');
            const date = new Date(txn.date);
            const isNegative = txn.amount < 0;

            row.innerHTML = `
                <td>${date.toLocaleDateString()}</td>
                <td>${txn.description}</td>
                <td>${txn.category ? txn.category.name : 'Uncategorized'}</td>
                <td class="amount-cell ${isNegative ? 'negative' : 'positive'}">
                    ${isNegative ? '-' : '+'}$${Math.abs(txn.amount).toFixed(2)}
                </td>
            `;
            tbody.appendChild(row);
        });

        if (transactions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; padding: 30px;">No transactions yet. Upload a statement to get started!</td></tr>';
        }
    } catch (error) {
        console.error('Error loading transactions:', error);
    }
}

// Load upload history
async function loadUploadHistory() {
    try {
        const response = await fetch(`${API_BASE}/uploads`);
        const uploads = await response.json();

        const historyDiv = document.getElementById('uploadHistory');
        historyDiv.innerHTML = '';

        uploads.forEach(upload => {
            const item = document.createElement('div');
            item.className = 'upload-item';

            const date = new Date(upload.upload_date);

            item.innerHTML = `
                <div class="upload-item-info">
                    <strong>${upload.filename}</strong>
                    <div style="font-size: 0.9em; color: #666; margin-top: 5px;">
                        ${date.toLocaleString()} • ${upload.transactions_count} transactions
                    </div>
                </div>
                <div class="upload-item-status ${upload.status}">
                    ${upload.status}
                </div>
            `;
            historyDiv.appendChild(item);
        });

        if (uploads.length === 0) {
            historyDiv.innerHTML = '<p style="text-align: center; color: #666;">No uploads yet</p>';
        }
    } catch (error) {
        console.error('Error loading upload history:', error);
    }
}
