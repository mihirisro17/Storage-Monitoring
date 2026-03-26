// Storage Management UI

function showStorageManagement() {
    const modal = document.getElementById('storageManagementModal');
    if (!modal) {
        createStorageManagementModal();
    }
    
    loadStorageList();
    document.getElementById('storageManagementModal').classList.add('active');
}

function createStorageManagementModal() {
    const modalHTML = `
        <div id="storageManagementModal" class="modal">
            <div class="modal-content modal-large">
                <div class="modal-header">
                    <h2><i class="fas fa-cog"></i> Storage Management</h2>
                    <button class="modal-close" onclick="closeStorageManagement()">&times;</button>
                </div>
                <div class="modal-body">
                    <div style="margin-bottom: 20px;">
                        <button class="btn btn-primary" onclick="showAddStorageForm()">
                            <i class="fas fa-plus"></i> Add New Storage
                        </button>
                    </div>
                    
                    <div id="storageManagementList">
                        <!-- Storage list will be loaded here -->
                    </div>
                    
                    <!-- Add/Edit Form -->
                    <div id="storageFormContainer" style="display: none;">
                        <!-- Form will be inserted here -->
                    </div>
                </div>
            </div>
        </div>
    `;
    
    document.body.insertAdjacentHTML('beforeend', modalHTML);
}

function closeStorageManagement() {
    document.getElementById('storageManagementModal').classList.remove('active');
}

async function loadStorageList() {
    try {
        const response = await fetch(`${API_BASE}/storages/config`);
        const result = await response.json();
        
        if (result.success) {
            displayStorageList(result.storages);
        }
    } catch (error) {
        console.error('Error loading storage list:', error);
        showNotification('Failed to load storage list', 'error');
    }
}

function displayStorageList(storages) {
    const container = document.getElementById('storageManagementList');
    
    const html = `
        <table class="detail-table">
            <thead>
                <tr>
                    <th>Name</th>
                    <th>Type</th>
                    <th>Hostname</th>
                    <th>Status</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
                ${storages.map(storage => `
                    <tr>
                        <td><strong>${storage.name}</strong></td>
                        <td><span class="storage-type-badge ${storage.type}">${storage.type.toUpperCase()}</span></td>
                        <td>${storage.hostname}</td>
                        <td>
                            <span class="status-badge ${storage.enabled ? 'online' : 'offline'}">
                                ${storage.enabled ? 'Enabled' : 'Disabled'}
                            </span>
                        </td>
                        <td>
                            <button class="btn btn-small" onclick="editStorage('${storage.name}')">
                                <i class="fas fa-edit"></i> Edit
                            </button>
                            <button class="btn btn-small" onclick="toggleStorage('${storage.name}', ${!storage.enabled})">
                                <i class="fas fa-${storage.enabled ? 'stop' : 'play'}-circle"></i> ${storage.enabled ? 'Disable' : 'Enable'}
                            </button>
                            <button class="btn btn-small btn-danger" onclick="deleteStorage('${storage.name}')">
                                <i class="fas fa-trash"></i> Delete
                            </button>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
    
    container.innerHTML = html;
}

function showAddStorageForm() {
    const formHTML = createStorageForm();
    document.getElementById('storageFormContainer').innerHTML = formHTML;
    document.getElementById('storageFormContainer').style.display = 'block';
    document.getElementById('storageManagementList').style.display = 'none';
}

async function editStorage(storageName) {
    try {
        const response = await fetch(`${API_BASE}/storages/config/${storageName}`);
        const result = await response.json();
        
        if (result.success) {
            const formHTML = createStorageForm(result.storage);
            document.getElementById('storageFormContainer').innerHTML = formHTML;
            document.getElementById('storageFormContainer').style.display = 'block';
            document.getElementById('storageManagementList').style.display = 'none';
        }
    } catch (error) {
        console.error('Error loading storage:', error);
        showNotification('Failed to load storage configuration', 'error');
    }
}

function createStorageForm(storage = null) {
    const isEdit = storage !== null;
    
    return `
        <div class="storage-form">
            <h3>${isEdit ? 'Edit' : 'Add'} Storage System</h3>
            
            <form id="storageForm" onsubmit="saveStorage(event, ${isEdit})">
                <div class="form-row">
                    <div class="form-group">
                        <label>Name *</label>
                        <input type="text" name="name" value="${storage?.name || ''}" required ${isEdit ? 'readonly' : ''}>
                    </div>
                    
                    <div class="form-group">
                        <label>Type *</label>
                        <select name="type" required>
                            <option value="netapp" ${storage?.type === 'netapp' ? 'selected' : ''}>NetApp</option>
                            <option value="infortrend" ${storage?.type === 'infortrend' ? 'selected' : ''}>Infortrend</option>
                            <option value="dell" ${storage?.type === 'dell' ? 'selected' : ''}>Dell</option>
                            <option value="hpe" ${storage?.type === 'hpe' ? 'selected' : ''}>HPE</option>
                        </select>
                    </div>
                </div>
                
                <div class="form-row">
                    <div class="form-group">
                        <label>Hostname/IP *</label>
                        <input type="text" name="hostname" value="${storage?.hostname || ''}" required>
                    </div>
                    
                    <div class="form-group">
                        <label>Port</label>
                        <input type="number" name="port" value="${storage?.port || 22}" min="1" max="65535">
                    </div>
                </div>
                
                <div class="form-row">
                    <div class="form-group">
                        <label>Username *</label>
                        <input type="text" name="username" value="${storage?.username || ''}" required>
                    </div>
                    
                    <div class="form-group">
                        <label>Password ${isEdit ? '(leave empty to keep current)' : '*'}</label>
                        <input type="password" name="password" ${!isEdit ? 'required' : ''}>
                    </div>
                </div>
                
                <div class="form-group">
                    <label>SSH Key Path (optional)</label>
                    <input type="text" name="ssh_key_path" value="${storage?.ssh_key_path || ''}">
                </div>
                
                <div class="form-group">
                    <label>Description</label>
                    <textarea name="description" rows="2">${storage?.description || ''}</textarea>
                </div>
                
                <div class="form-group">
                    <label>
                        <input type="checkbox" name="enabled" ${storage?.enabled !== false ? 'checked' : ''}>
                        Enabled
                    </label>
                </div>
                
                <div class="form-actions">
                    <button type="submit" class="btn btn-primary">
                        <i class="fas fa-save"></i> Save
                    </button>
                    <button type="button" class="btn" onclick="testConnection()">
                        <i class="fas fa-plug"></i> Test Connection
                    </button>
                    <button type="button" class="btn" onclick="cancelStorageForm()">
                        <i class="fas fa-times"></i> Cancel
                    </button>
                </div>
            </form>
        </div>
    `;
}

async function saveStorage(event, isEdit) {
    event.preventDefault();
    
    const form = event.target;
    const formData = new FormData(form);
    
    const storage = {
        name: formData.get('name'),
        type: formData.get('type'),
        hostname: formData.get('hostname'),
        port: parseInt(formData.get('port')),
        username: formData.get('username'),
        password: formData.get('password') || null,
        ssh_key_path: formData.get('ssh_key_path') || null,
        description: formData.get('description'),
        enabled: formData.get('enabled') === 'on',
        timeout: 30
    };
    
    try {
        const url = isEdit 
            ? `${API_BASE}/storages/config/${storage.name}`
            : `${API_BASE}/storages/config`;
        
        const method = isEdit ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(storage)
        });
        
        const result = await response.json();
        
        if (result.success) {
            showNotification(`Storage ${isEdit ? 'updated' : 'created'} successfully`, 'success');
            cancelStorageForm();
            loadStorageList();
        } else {
            showNotification(result.error || 'Failed to save storage', 'error');
        }
    } catch (error) {
        console.error('Error saving storage:', error);
        showNotification('Failed to save storage', 'error');
    }
}

async function deleteStorage(storageName) {
    if (!confirm(`Are you sure you want to delete storage "${storageName}"?`)) {
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE}/storages/config/${storageName}`, {
            method: 'DELETE'
        });
        
        const result = await response.json();
        
        if (result.success) {
            showNotification('Storage deleted successfully', 'success');
            loadStorageList();
        } else {
            showNotification(result.error || 'Failed to delete storage', 'error');
        }
    } catch (error) {
        console.error('Error deleting storage:', error);
        showNotification('Failed to delete storage', 'error');
    }
}

async function toggleStorage(storageName, enabled) {
    try {
        const response = await fetch(`${API_BASE}/storages/config/${storageName}/toggle`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ enabled })
        });
        
        const result = await response.json();
        
        if (result.success) {
            showNotification(`Storage ${enabled ? 'enabled' : 'disabled'} successfully`, 'success');
            loadStorageList();
        } else {
            showNotification(result.error || 'Failed to toggle storage', 'error');
        }
    } catch (error) {
        console.error('Error toggling storage:', error);
        showNotification('Failed to toggle storage', 'error');
    }
}

async function testConnection() {
    const form = document.getElementById('storageForm');
    const formData = new FormData(form);
    
    const storage = {
        name: formData.get('name'),
        type: formData.get('type'),
        hostname: formData.get('hostname'),
        port: parseInt(formData.get('port')),
        username: formData.get('username'),
        password: formData.get('password'),
        ssh_key_path: formData.get('ssh_key_path') || null,
        timeout: 30
    };
    
    try {
        showNotification('Testing connection...', 'info');
        
        const response = await fetch(`${API_BASE}/storages/test-connection`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(storage)
        });
        
        const result = await response.json();
        
        if (result.success) {
            showNotification('Connection successful!', 'success');
        } else {
            showNotification(result.error || 'Connection failed', 'error');
        }
    } catch (error) {
        console.error('Error testing connection:', error);
        showNotification('Failed to test connection', 'error');
    }
}

function cancelStorageForm() {
    document.getElementById('storageFormContainer').style.display = 'none';
    document.getElementById('storageManagementList').style.display = 'block';
}
