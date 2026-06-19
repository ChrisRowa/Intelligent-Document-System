const socket = io();

// UI Elements
const sidebar = document.getElementById('sidebar');
const logContainer = document.getElementById('log-container');
const progressBar = document.getElementById('progress-bar');
const progressText = document.getElementById('progress-text');
const currentFile = document.getElementById('current-file');
const fileResults = document.getElementById('file-results-body');
const sysStatus = document.getElementById('sys-status');
const sysStatusIcon = document.getElementById('status-icon');

// --- Navigation Logic ---
function switchView(viewName) {
    // Hide all sections
    document.querySelectorAll('.view-section').forEach(section => {
        section.classList.remove('active');
    });
    
    // Deactivate all nav links
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
    });

    // Activate selected
    const targetSection = document.getElementById(`view-${viewName}`);
    if (targetSection) targetSection.classList.add('active');
    
    // Update breadcrumb
    const breadcrumb = document.getElementById('breadcrumb-current');
    const navLink = document.querySelector(`[onclick="switchView('${viewName}')"]`);
    if (navLink) {
        navLink.classList.add('active');
        breadcrumb.innerText = navLink.querySelector('.nav-text').innerText;
    }
    
    // Auto-close sidebar on mobile
    if (window.innerWidth < 768) {
        sidebar.classList.remove('mobile-open');
    }
}

function toggleSidebar() {
    sidebar.classList.toggle('collapsed');
}

// --- Socket Events ---
socket.on('connect', () => {
    addLog('System Connected to CA Intelligence Engine', 'success');
    sysStatusIcon.className = 'fas fa-check-circle me-2';
});

socket.on('status', (data) => {
    if (data.phase === 'processing') {
        const percent = (data.current / data.total) * 100;
        progressBar.style.width = `${percent}%`;
        progressText.innerText = `Analyzing Document ${data.current} of ${data.total}`;
        currentFile.innerText = data.file || '...';
        sysStatusIcon.className = 'fas fa-cog fa-spin me-2';
    } else if (data.phase === 'completed') {
        addLog('Batch processing operation successful.', 'success');
        updateSummary(data.results);
        sysStatusIcon.className = 'fas fa-check-circle me-2';
        document.getElementById('download-actions').style.display = 'flex';
        progressBar.classList.remove('progress-fill-animated');
    } else if (data.phase === 'error') {
        addLog(`Critical Engine Error: ${data.message}`, 'error');
        sysStatusIcon.className = 'fas fa-exclamation-circle me-2';
    } else {
        addLog(data.message);
    }
});

socket.on('file_done', (data) => {
    const row = document.createElement('tr');
    row.innerHTML = `
        <td class="fw-medium">${data.file}</td>
        <td><span class="badge-pro ${getTypeBadge(data.type)}">${data.type}</span></td>
        <td><span class="badge-pro ${data.status === 'Success' ? 'badge-success' : 'badge-error'}">${data.status}</span></td>
        <td class="mono fw-bold">${(data.confidence * 100).toFixed(1)}%</td>
    `;
    fileResults.prepend(row);
});

socket.on('log', (data) => {
    addLog(data.message);
});

// --- Helper Functions ---
function addLog(msg, type = 'info') {
    const div = document.createElement('div');
    div.className = `log-entry log-${type}`;
    div.innerHTML = `<span class="timestamp">${new Date().toLocaleTimeString()}</span> ${msg}`;
    logContainer.prepend(div);
}

function getTypeBadge(type) {
    const mapping = {
        'Invoice': 'badge-info',
        'Bill': 'badge-warning',
        'Receipt': 'badge-success',
        'PAN Card': 'badge-info',
        'GST Document': 'badge-success'
    };
    return mapping[type] || 'badge-secondary';
}

function updateSummary(results) {
    if (!results) return;
    document.getElementById('stat-success').innerText = results.success;
    document.getElementById('stat-failed').innerText = results.failed;
}

// --- Action Functions ---
function startProcessing() {
    fileResults.innerHTML = '';
    progressBar.style.width = '0%';
    progressText.innerText = 'Engaging AI Processor...';
    document.getElementById('download-actions').style.display = 'none';
    
    fetch('/api/v1/process', { method: 'POST' })
        .then(res => res.json())
        .then(data => {
            if (data.error) addLog(data.error, 'error');
            else addLog('Processing sequence initiated.', 'info');
        });
}

function handleUpload(event) {
    const files = event.target.files;
    if (!files || files.length === 0) return;

    const formData = new FormData();
    for (const file of files) {
        formData.append('files', file);
    }

    addLog(`Ingesting ${files.length} document assets...`, 'info');
    
    fetch('/api/upload', {
        method: 'POST',
        body: formData
    })
    .then(res => res.json())
    .then(data => {
        addLog(`Vault Ingestion Successful: ${data.message}`, 'success');
        refreshStats();
    })
    .catch(err => addLog(`Ingestion failure: ${err}`, 'error'));
}

function refreshStats() {
    fetch('/api/v1/status')
        .then(res => res.json())
        .then(data => {
            document.getElementById('stat-ready').innerText = data.input_files;
            sysStatus.innerText = data.status;
        });
}

// --- Initial Load ---
document.addEventListener('DOMContentLoaded', () => {
    refreshStats();
    // Default view
    switchView('process');
});
