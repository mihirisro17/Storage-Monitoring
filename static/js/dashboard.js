// Configuration - use base_path from template
const BASE_PATH = window.BASE_PATH || "/monitoring_storage";
const API_BASE = `${BASE_PATH}/api`;
const REFRESH_INTERVAL = 60000; // 60 seconds

// State
let storageData = [];
let alertsData = [];
let autoRefreshInterval = null;

// Initialize dashboard
document.addEventListener("DOMContentLoaded", () => {
  console.log("BASE_PATH:", BASE_PATH);
  console.log("API_BASE:", API_BASE);
  initializeEventListeners();
  loadDashboardData();
  startAutoRefresh();
});

// Event Listeners
function initializeEventListeners() {
  // Refresh button
  document.getElementById("refreshBtn").addEventListener("click", () => {
    loadDashboardData();
    showNotification("Refreshing data...", "info");
  });

  // View alerts button
  document.getElementById("viewAlertsBtn")?.addEventListener("click", () => {
    showAlertsModal();
  });

  // Modal close buttons
  document.querySelectorAll(".modal-close").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.target.closest(".modal").classList.remove("active");
    });
  });

  // Close modal on outside click
  document.querySelectorAll(".modal").forEach((modal) => {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) {
        modal.classList.remove("active");
      }
    });
  });
}

// Update overview statistics
function updateOverview(storages) {
    const totalStorages = storages.length;
    const onlineStorages = storages.filter(s => s.status === 'online').length;
    const offlineStorages = totalStorages - onlineStorages;
    
    // Calculate total capacity from volumes with detailed logging
    let totalCapacityTB = 0;
    let totalUsedTB = 0;
    let volumeCount = 0;
    let parsedCount = 0;
    
    console.log('=== Starting capacity calculation ===');
    
    storages.forEach((storage, storageIdx) => {
        if (storage.volumes && Array.isArray(storage.volumes)) {
            console.log(`Storage ${storageIdx} (${storage.name}): ${storage.volumes.length} volumes`);
            
            storage.volumes.forEach((volume, volIdx) => {
                volumeCount++;
                
                const sizeStr = volume.size;
                console.log(`  Volume ${volIdx}: ${volume.name} = ${sizeStr}`);
                
                if (!sizeStr || sizeStr === 'N/A' || sizeStr === 'invalid') {
                    console.log(`    ⚠️ Skipped - invalid size`);
                    return;
                }
                
                try {
                    // Extract number and unit
                    const match = sizeStr.toString().trim().match(/^([\d.]+)\s*([A-Za-z]+)$/);
                    
                    if (match) {
                        const value = parseFloat(match[1]);
                        const unit = match[2].toUpperCase();
                        
                        console.log(`    Parsed: ${value} ${unit}`);
                        
                        if (!isNaN(value) && value > 0) {
                            let sizeInTB = 0;
                            
                            switch(unit) {
                                case 'TB':
                                    sizeInTB = value;
                                    break;
                                case 'GB':
                                    sizeInTB = value / 1024;
                                    break;
                                case 'MB':
                                    sizeInTB = value / (1024 * 1024);
                                    break;
                                case 'KB':
                                    sizeInTB = value / (1024 * 1024 * 1024);
                                    break;
                                case 'PB':
                                    sizeInTB = value * 1024;
                                    break;
                                default:
                                    console.warn(`    ⚠️ Unknown unit: ${unit}`);
                            }
                            
                            if (sizeInTB > 0) {
                                totalCapacityTB += sizeInTB;
                                parsedCount++;
                                
                                const usedPercent = parseFloat(volume.used_percent) || 0;
                                totalUsedTB += (sizeInTB * usedPercent / 100);
                                
                                console.log(`    ✓ Added ${sizeInTB.toFixed(3)} TB (total now: ${totalCapacityTB.toFixed(2)} TB)`);
                            }
                        }
                    } else {
                        console.log(`    ⚠️ No match for: ${sizeStr}`);
                    }
                } catch (e) {
                    console.error(`    ❌ Error:`, e);
                }
            });
        }
    });
    
    console.log(`=== Calculation complete ===`);
    console.log(`Total volumes: ${volumeCount}, Parsed: ${parsedCount}`);
    console.log(`Total capacity: ${totalCapacityTB} TB`);
    console.log(`Total used: ${totalUsedTB} TB`);
    
    // Calculate totals
    const totalVolumes = storages.reduce((sum, s) => sum + (s.volumes?.length || 0), 0);
    const totalDisks = storages.reduce((sum, s) => sum + (s.disk_info?.total_disks || 0), 0);
    const healthyDisks = storages.reduce((sum, s) => sum + (s.disk_info?.healthy_disks || 0), 0);
    const failedDisks = totalDisks - healthyDisks;
    
    const avgUsage = storages.length > 0
        ? storages.reduce((sum, s) => sum + (parseFloat(s.avg_usage) || 0), 0) / storages.length
        : 0;
    
    // Format capacity display
    let capacityDisplay = 'Calculating...';
    let usedDisplay = '0 TB';
    let usedPercent = 0;
    
    if (totalCapacityTB > 0 && !isNaN(totalCapacityTB)) {
        if (totalCapacityTB >= 1000) {
            capacityDisplay = `${(totalCapacityTB / 1024).toFixed(2)} PB`;
        } else if (totalCapacityTB >= 1) {
            capacityDisplay = `${totalCapacityTB.toFixed(2)} TB`;
        } else if (totalCapacityTB >= 0.001) {
            capacityDisplay = `${(totalCapacityTB * 1024).toFixed(2)} GB`;
        } else {
            capacityDisplay = `${(totalCapacityTB * 1024 * 1024).toFixed(2)} MB`;
        }
        
        if (totalUsedTB > 0 && !isNaN(totalUsedTB)) {
            if (totalUsedTB >= 1000) {
                usedDisplay = `${(totalUsedTB / 1024).toFixed(2)} PB`;
            } else if (totalUsedTB >= 1) {
                usedDisplay = `${totalUsedTB.toFixed(2)} TB`;
            } else {
                usedDisplay = `${(totalUsedTB * 1024).toFixed(2)} GB`;
            }
            
            usedPercent = ((totalUsedTB / totalCapacityTB) * 100).toFixed(1);
        }
    } else {
        capacityDisplay = '0 TB';
        console.warn('⚠️ Total capacity is 0 or NaN!');
    }
    
    console.log(`Final display: ${capacityDisplay}`);
    
    // Update DOM
    document.getElementById('totalStorages').textContent = totalStorages;
    document.getElementById('onlineStorages').textContent = onlineStorages;
    document.getElementById('offlineStorages').textContent = offlineStorages;
    document.getElementById('totalCapacity').textContent = capacityDisplay;
    document.getElementById('usedStorage').textContent = `${usedDisplay} (${usedPercent}%)`;
    document.getElementById('totalVolumes').textContent = totalVolumes;
    document.getElementById('totalDisks').textContent = totalDisks;
    document.getElementById('healthyDisks').textContent = healthyDisks;
    document.getElementById('failedDisks').textContent = failedDisks;
    document.getElementById('avgUsage').textContent = `${avgUsage.toFixed(1)}%`;
    
    updateDiskHealthIndicator(healthyDisks, failedDisks);
}


// Update disk health indicator color
function updateDiskHealthIndicator(healthy, failed) {
  const healthyElement = document.getElementById("healthyDisks");
  const failedElement = document.getElementById("failedDisks");

  if (!healthyElement || !failedElement) return;

  // Color code based on health
  if (failed > 0) {
    healthyElement.style.color = "var(--warning-color)";
    failedElement.style.color = "var(--danger-color)";
    failedElement.style.fontWeight = "bold";
  } else {
    healthyElement.style.color = "var(--success-color)";
    failedElement.style.color = "var(--text-primary)";
  }
}

// Load all dashboard data
async function loadDashboardData() {
    try {
        // Show loading state
        showLoading(true);
        
        console.log('Fetching from:', `${API_BASE}/storages`, `${API_BASE}/alerts`);
        
        // Fetch data
        const [storagesResponse, alertsResponse] = await Promise.all([
            fetch(`${API_BASE}/storages`),
            fetch(`${API_BASE}/alerts`)
        ]);
        
        const storagesResult = await storagesResponse.json();
        const alertsResult = await alertsResponse.json();
        
        if (storagesResult.success) {
            storageData = storagesResult.data;
            updateDashboard();
        }
        
        if (alertsResult.success) {
            alertsData = alertsResult.alerts;
            updateAlertBanner(alertsResult.summary);
        }
        
        updateLastUpdateTime();
        showLoading(false);
        
    } catch (error) {
        console.error('Error loading dashboard data:', error);
        showNotification('Failed to load data: ' + error.message, 'error');
        showLoading(false);
    }
}


// Update dashboard display
function updateDashboard() {
  updateSummaryCards();
  updateStorageGrid();
}
// Show notification
function showNotification(message, type = 'info') {
    console.log(`[${type.toUpperCase()}] ${message}`);
    
    // Create notification element if it doesn't exist
    let notification = document.getElementById('notification');
    if (!notification) {
        notification = document.createElement('div');
        notification.id = 'notification';
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 15px 20px;
            border-radius: 8px;
            color: white;
            font-weight: 500;
            z-index: 10000;
            animation: slideIn 0.3s ease-out;
            max-width: 400px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        `;
        document.body.appendChild(notification);
    }
    
    // Set color based on type
    const colors = {
        'info': '#3b82f6',
        'success': '#10b981',
        'error': '#ef4444',
        'warning': '#f59e0b'
    };
    
    notification.style.backgroundColor = colors[type] || colors['info'];
    notification.textContent = message;
    notification.style.display = 'block';
    
    // Auto hide after 3 seconds
    setTimeout(() => {
        notification.style.display = 'none';
    }, 3000);
}


// Update summary cards with safe DOM updates
function updateSummaryCards() {
    const onlineStorages = storageData.filter(s => s.status === 'online').length;
    const totalDisks = storageData.reduce((sum, s) => sum + (s.disk_info?.total_disks || 0), 0);
    const healthyDisks = storageData.reduce((sum, s) => sum + (s.disk_info?.healthy_disks || 0), 0);
    const totalVolumes = storageData.reduce((sum, s) => sum + (s.volumes?.length || 0), 0);
    
    // Calculate total capacity from volumes
    let totalCapacityTB = 0;
    let totalUsedTB = 0;
    
    storageData.forEach(storage => {
        if (storage.volumes && Array.isArray(storage.volumes)) {
            storage.volumes.forEach(volume => {
                try {
                    const sizeStr = (volume.size || '0GB').toString().trim();
                    const match = sizeStr.match(/^([\d.]+)\s*([A-Za-z]+)$/);
                    
                    if (match) {
                        const value = parseFloat(match[1]);
                        const unit = match[2].toUpperCase();
                        
                        if (!isNaN(value) && value > 0) {
                            let sizeInTB = 0;
                            
                            switch(unit) {
                                case 'TB':
                                    sizeInTB = value;
                                    break;
                                case 'GB':
                                    sizeInTB = value / 1024;
                                    break;
                                case 'MB':
                                    sizeInTB = value / (1024 * 1024);
                                    break;
                                case 'PB':
                                    sizeInTB = value * 1024;
                                    break;
                            }
                            
                            if (sizeInTB > 0) {
                                totalCapacityTB += sizeInTB;
                                const usedPercent = parseFloat(volume.used_percent) || 0;
                                totalUsedTB += (sizeInTB * usedPercent / 100);
                            }
                        }
                    }
                } catch (e) {
                    console.warn('Error parsing volume:', volume.name, volume.size, e);
                }
            });
        }
    });
    
    // Format capacity display
    let capacityDisplay = '0 TB';
    let usedDisplay = '0 TB';
    let usedPercent = 0;
    
    if (totalCapacityTB > 0 && !isNaN(totalCapacityTB)) {
        if (totalCapacityTB >= 1000) {
            capacityDisplay = `${(totalCapacityTB / 1024).toFixed(2)} PB`;
        } else if (totalCapacityTB >= 1) {
            capacityDisplay = `${totalCapacityTB.toFixed(2)} TB`;
        } else if (totalCapacityTB >= 0.001) {
            capacityDisplay = `${(totalCapacityTB * 1024).toFixed(2)} GB`;
        }
        
        if (totalUsedTB > 0 && !isNaN(totalUsedTB)) {
            if (totalUsedTB >= 1000) {
                usedDisplay = `${(totalUsedTB / 1024).toFixed(2)} PB`;
            } else if (totalUsedTB >= 1) {
                usedDisplay = `${totalUsedTB.toFixed(2)} TB`;
            } else {
                usedDisplay = `${(totalUsedTB * 1024).toFixed(2)} GB`;
            }
            
            usedPercent = ((totalUsedTB / totalCapacityTB) * 100).toFixed(1);
        }
    }
    
    console.log(`Total capacity: ${totalCapacityTB.toFixed(2)} TB = ${capacityDisplay}`);
    
    // Safe DOM updates - only update if element exists
    const updateElement = (id, value) => {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = value;
        } else {
            console.warn(`Element not found: ${id}`);
        }
    };
    
    updateElement('totalStorages', storageData.length);
    updateElement('onlineStorages', `${onlineStorages} online`);
    updateElement('totalDisks', totalDisks);
    updateElement('healthyDisks', `${healthyDisks} healthy`);
    updateElement('totalVolumes', totalVolumes);
    updateElement('totalCapacity', capacityDisplay);
    updateElement('usedStorage', `${usedDisplay} (${usedPercent}%)`);
    
    // Update alerts
    const totalAlerts = alertsData?.length || 0;
    updateElement('totalAlerts', totalAlerts);
    
    const alertStatus = document.getElementById('alertStatus');
    if (alertStatus) {
        if (totalAlerts > 0) {
            alertStatus.textContent = `${totalAlerts} active`;
            alertStatus.classList.add('alert');
        } else {
            alertStatus.textContent = 'No alerts';
            alertStatus.classList.remove('alert');
        }
    }
}



// Update storage grid
function updateStorageGrid() {
  const container = document.getElementById("storageSystemsContainer");
  container.innerHTML = "";

  storageData.forEach((storage) => {
    const card = createStorageCard(storage);
    container.appendChild(card);
  });
}

// Create storage card element
// Create storage card element
function createStorageCard(storage) {
  const card = document.createElement("div");
  card.className = `storage-card ${storage.status}`;

  const totalDisks = storage.disk_info?.total_disks || 0;
  const healthyDisks = storage.disk_info?.healthy_disks || 0;
  const failedDisks = storage.disk_info?.failed_disks?.length || 0;
  const totalVolumes = storage.volumes?.length || 0;
  const totalAggregates = storage.aggregates?.length || 0;

  // Get storage type
  const storageType = storage.type || "netapp";
  const storageTypeBadge = storageType.toUpperCase();

  // Calculate usage - prefer aggregates, fallback to volumes
  let avgUsage = 0;
  let usageSource = "aggregates";

  if (storage.aggregates && storage.aggregates.length > 0) {
    avgUsage =
      storage.aggregates.reduce(
        (sum, agg) => sum + (agg.used_percent || 0),
        0
      ) / storage.aggregates.length;
    usageSource = "aggregates";
  } else if (storage.volumes && storage.volumes.length > 0) {
    avgUsage =
      storage.volumes.reduce((sum, vol) => sum + (vol.used_percent || 0), 0) /
      storage.volumes.length;
    usageSource = "volumes";
  }

  const usageClass =
    avgUsage >= 90 ? "critical" : avgUsage >= 80 ? "warning" : "";
  const progressClass =
    avgUsage >= 90 ? "critical" : avgUsage >= 80 ? "warning" : "";

  card.innerHTML = `
        <div class="storage-card-header">
            <div style="flex: 1;">
                <div class="storage-name">
                    ${storage.name}
                    <span class="storage-type-badge ${storageType.toLowerCase()}">${storageTypeBadge}</span>
                </div>
                <div class="storage-hostname">
                    <i class="fas fa-network-wired"></i> ${
                      storage.hostname || "N/A"
                    }
                </div>
                <div class="storage-description">${
                  storage.description || ""
                }</div>
            </div>
            <span class="storage-status ${
              storage.status
            }">${storage.status.toUpperCase()}</span>
        </div>
        
        ${
          storage.status === "online"
            ? `
            <div class="storage-metrics">
                <div class="metric-item">
                    <span class="metric-label">Disks</span>
                    <span class="metric-value ${
                      failedDisks > 0 ? "critical" : ""
                    }">${healthyDisks}/${totalDisks}</span>
                </div>
                
                <div class="metric-item">
                    <span class="metric-label">Volumes</span>
                    <span class="metric-value">${totalVolumes}</span>
                </div>
                
                <div class="metric-item">
                    <span class="metric-label">Aggregates</span>
                    <span class="metric-value">${totalAggregates}</span>
                </div>
                
                <div class="metric-item">
                    <span class="metric-label">Avg Usage</span>
                    <span class="metric-value ${usageClass}">${avgUsage.toFixed(
                1
              )}%</span>
                    <div class="progress-bar-container">
                        <div class="progress-bar ${progressClass}" style="width: ${avgUsage}%"></div>
                    </div>
                </div>
            </div>
        `
            : `
            <div class="storage-error">
                <i class="fas fa-exclamation-circle"></i>
                ${storage.error || "Storage offline or unreachable"}
            </div>
        `
        }
    `;

  if (storage.status === "online") {
    card.addEventListener("click", () => showStorageDetail(storage));
  }

  return card;
}

// Show storage detail modal
// function showStorageDetail(storage) {
//     const modal = document.getElementById('storageDetailModal');
//     const nameElement = document.getElementById('storageDetailName');
//     const contentElement = document.getElementById('storageDetailContent');

//     nameElement.textContent = storage.name;

//     // Format version text
//     const versionText = storage.system_info?.version || 'N/A';
//     const versionDisplay = versionText.length > 50
//         ? `<div class="version-text">${versionText}</div>`
//         : `<span class="detail-value">${versionText}</span>`;

//     // Storage type badge
//     const storageType = storage.type || 'netapp';
//     const typeBadgeClass = storageType.toLowerCase();

//     let detailHTML = `
//         <div class="detail-section">
//             <h3>
//                 <i class="fas fa-info-circle"></i> System Information
//                 <span class="storage-type-badge ${typeBadgeClass}" style="margin-left: 10px;">${storageType.toUpperCase()}</span>
//             </h3>
//             <div class="detail-grid">
//                 <div class="detail-item">
//                     <span class="detail-label">Storage Name</span>
//                     <span class="detail-value">${storage.name}</span>
//                 </div>
//                 <div class="detail-item">
//                     <span class="detail-label">Hostname / IP</span>
//                     <span class="detail-value" style="font-family: 'Courier New', monospace; color: var(--primary-color);">
//                         <i class="fas fa-network-wired"></i> ${storage.hostname}
//                     </span>
//                 </div>
//                 <div class="detail-item">
//                     <span class="detail-label">Status</span>
//                     <span class="status-badge online">
//                         <i class="fas fa-check-circle"></i>
//                         ${storage.status.toUpperCase()}
//                     </span>
//                 </div>
//                 <div class="detail-item">
//                     <span class="detail-label">Description</span>
//                     <span class="detail-value">${storage.description || 'N/A'}</span>
//                 </div>
//                 <div class="detail-item" style="grid-column: 1 / -1;">
//                     <span class="detail-label">Version / System Info</span>
//                     ${versionDisplay}
//                 </div>
//             </div>
//         </div>

//         <div class="detail-section">
//             <h3><i class="fas fa-hdd"></i> Disk Information</h3>
//             <div class="detail-grid">
//                 <div class="detail-item">
//                     <span class="detail-label">Total Disks</span>
//                     <span class="detail-value">${storage.disk_info?.total_disks || 0}</span>
//                 </div>
//                 <div class="detail-item">
//                     <span class="detail-label">Healthy Disks</span>
//                     <span class="detail-value text-success">
//                         <i class="fas fa-check-circle"></i> ${storage.disk_info?.healthy_disks || 0}
//                     </span>
//                 </div>
//                 <div class="detail-item">
//                     <span class="detail-label">Failed Disks</span>
//                     <span class="detail-value ${(storage.disk_info?.failed_disks?.length || 0) > 0 ? 'text-danger' : ''}">
//                         ${(storage.disk_info?.failed_disks?.length || 0) > 0
//                             ? `<i class="fas fa-exclamation-circle"></i> ${storage.disk_info.failed_disks.length}`
//                             : `<i class="fas fa-check-circle"></i> 0`
//                         }
//                     </span>
//                 </div>
//             </div>

//             ${storage.disk_info?.failed_disks && storage.disk_info.failed_disks.length > 0 ? `
//                 <div style="margin-top: 15px;">
//                     <div class="error-message">
//                         <i class="fas fa-exclamation-triangle"></i>
//                         <span><strong>Failed Disks:</strong> ${storage.disk_info.failed_disks.map(d => d.name).join(', ')}</span>
//                     </div>
//                 </div>
//             ` : ''}

//             ${storage.disk_info?.disk_types && Object.keys(storage.disk_info.disk_types).length > 0 ? `
//                 <div style="margin-top: 15px;">
//                     <h4 style="font-size: 14px; margin-bottom: 10px; color: var(--text-secondary);">Disk Types</h4>
//                     <div class="detail-grid" style="grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));">
//                         ${Object.entries(storage.disk_info.disk_types).map(([type, count]) => `
//                             <div class="detail-item">
//                                 <span class="detail-label">${type}</span>
//                                 <span class="detail-value">${count} disks</span>
//                             </div>
//                         `).join('')}
//                     </div>
//                 </div>
//             ` : ''}

//             ${storage.disk_info?.disks && storage.disk_info.disks.length > 0 ? `
//                 <div style="margin-top: 20px;">
//                     <h4 style="font-size: 14px; margin-bottom: 10px; color: var(--text-secondary); display: flex; justify-content: space-between; align-items: center;">
//                         <span><i class="fas fa-list"></i> All Disks (${storage.disk_info.disks.length})</span>
//                         <div style="display: flex; gap: 10px;">
//                             <button onclick='exportDiskDetailsToCSV(${JSON.stringify(storage.name)}, ${JSON.stringify(storage.disk_info.disks)})'
//                                     style="background: #10b981; color: white; border: none; padding: 5px 15px; border-radius: 4px; cursor: pointer; font-size: 12px;">
//                                 <i class="fas fa-download"></i> Export CSV
//                             </button>
//                             <button onclick="toggleDiskDetails()"
//                                     style="background: var(--primary-color); color: white; border: none; padding: 5px 15px; border-radius: 4px; cursor: pointer; font-size: 12px;">
//                                 <i class="fas fa-chevron-down" id="diskToggleIcon"></i> Show/Hide
//                             </button>
//                         </div>
//                     </h4>
//                     <div id="diskDetailsTable" style="display: none; max-height: 400px; overflow-y: auto; border-radius: 8px; margin-top: 10px;">
//                         <table class="detail-table">
//                             <thead style="position: sticky; top: 0; z-index: 10;">
//                                 <tr>
//                                     <th>Disk</th>
//                                     <th>Model</th>
//                                     <th>Type</th>
//                                     <th>Size</th>
//                                     <th>Serial Number</th>
//                                     <th>Firmware</th>
//                                     <th>State</th>
//                                 </tr>
//                             </thead>
//                             <tbody>
//                                 ${storage.disk_info.disks.map(disk => {
//                                     const stateClass = disk.state === 'online' ? 'text-success' :
//                                                       disk.state === 'spare' ? 'text-warning' : 'text-danger';
//                                     const stateIcon = disk.state === 'online' ? 'fa-check-circle' :
//                                                      disk.state === 'spare' ? 'fa-circle' : 'fa-exclamation-circle';

//                                     return `
//                                         <tr style="background: ${disk.state !== 'online' && disk.state !== 'spare' ? '#fff5f5' : ''}">
//                                             <td><strong>${disk.name}</strong></td>
//                                             <td style="font-size: 11px; max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${disk.model || 'N/A'}">${disk.model || 'N/A'}</td>
//                                             <td>
//                                                 <span style="background: #e3f2fd; color: #1976d2; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 600;">
//                                                     ${disk.type || 'DISK'}
//                                                 </span>
//                                             </td>
//                                             <td>${disk.size || 'N/A'}</td>
//                                             <td style="font-family: 'Courier New', monospace; font-size: 11px;">${disk.serial || 'N/A'}</td>
//                                             <td style="font-size: 11px;">${disk.firmware || 'N/A'}</td>
//                                             <td>
//                                                 <span class="${stateClass}">
//                                                     <i class="fas ${stateIcon}"></i>
//                                                     <strong>${disk.state.toUpperCase()}</strong>
//                                                 </span>
//                                             </td>
//                                         </tr>
//                                     `;
//                                 }).join('')}
//                             </tbody>
//                         </table>
//                     </div>
//                 </div>
//             ` : ''}
//         </div>
//     `;

//     // Aggregates section
//     if (storage.aggregates && storage.aggregates.length > 0) {
//         const validAggregates = storage.aggregates.filter(agg =>
//             agg.name &&
//             agg.name !== 'Error:' &&
//             agg.size &&
//             agg.size !== 'invalid'
//         );

//         if (validAggregates.length > 0) {
//             detailHTML += `
//                 <div class="detail-section">
//                     <h3><i class="fas fa-layer-group"></i> Aggregates / Pools</h3>
//                     <table class="detail-table">
//                         <thead>
//                             <tr>
//                                 <th>Name</th>
//                                 <th>Size</th>
//                                 <th>Available</th>
//                                 <th>Usage</th>
//                                 <th>State</th>
//                             </tr>
//                         </thead>
//                         <tbody>
//                             ${validAggregates.map(agg => `
//                                 <tr>
//                                     <td><strong>${agg.name}</strong></td>
//                                     <td>${agg.size}</td>
//                                     <td>${agg.available}</td>
//                                     <td>
//                                         <span class="${agg.used_percent >= 90 ? 'text-danger' : agg.used_percent >= 80 ? 'text-warning' : 'text-success'}">
//                                             <strong>${agg.used_percent}%</strong>
//                                         </span>
//                                         <div class="progress-bar-container" style="margin-top: 4px;">
//                                             <div class="progress-bar ${agg.used_percent >= 90 ? 'critical' : agg.used_percent >= 80 ? 'warning' : ''}"
//                                                  style="width: ${agg.used_percent}%"></div>
//                                         </div>
//                                     </td>
//                                     <td>
//                                         <span class="status-badge ${agg.state === 'online' ? 'online' : 'offline'}">
//                                             ${agg.state}
//                                         </span>
//                                     </td>
//                                 </tr>
//                             `).join('')}
//                         </tbody>
//                     </table>
//                 </div>
//             `;
//         } else {
//             detailHTML += `
//                 <div class="detail-section">
//                     <h3><i class="fas fa-layer-group"></i> Aggregates / Pools</h3>
//                     <div class="empty-state">
//                         <i class="fas fa-inbox"></i>
//                         <p>No aggregate data available</p>
//                     </div>
//                 </div>
//             `;
//         }
//     }

//     // Volumes section
//     if (storage.volumes && storage.volumes.length > 0) {
//         const validVolumes = storage.volumes.filter(vol =>
//             vol.name &&
//             vol.size &&
//             vol.size !== 'invalid'
//         );

//         if (validVolumes.length > 0) {
//             const sortedVolumes = [...validVolumes].sort((a, b) =>
//                 (b.used_percent || 0) - (a.used_percent || 0)
//             );

//             const criticalVolumes = sortedVolumes.filter(v => v.used_percent >= 90);
//             const warningVolumes = sortedVolumes.filter(v => v.used_percent >= 80 && v.used_percent < 90);
//             const normalVolumes = sortedVolumes.filter(v => v.used_percent < 80);

//             const totalSize = validVolumes.reduce((sum, vol) => {
//                 const size = parseFloat(vol.size.replace(/[^0-9.]/g, ''));
//                 const unit = vol.size.match(/[A-Z]+/i)?.[0] || 'GB';
//                 const multiplier = unit === 'TB' ? 1 : unit === 'GB' ? 0.001 : unit === 'PB' ? 1000 : 1;
//                 return sum + (size * multiplier);
//             }, 0);

//             const avgUsage = validVolumes.reduce((sum, vol) => sum + vol.used_percent, 0) / validVolumes.length;

//             detailHTML += `
//                 <div class="detail-section">
//                     <h3>
//                         <i class="fas fa-folder"></i> Volumes
//                         <span style="font-weight: normal; font-size: 14px; color: var(--text-secondary);">
//                             (${validVolumes.length} total - ${totalSize.toFixed(2)} TB)
//                         </span>
//                     </h3>

//                     <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-bottom: 20px; background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05);">
//                         <div style="text-align: center; padding: 10px; background: #f8f9fa; border-radius: 6px;">
//                             <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">TOTAL VOLUMES</div>
//                             <div style="font-size: 24px; font-weight: 700; color: var(--primary-color);">${validVolumes.length}</div>
//                         </div>
//                         <div style="text-align: center; padding: 10px; background: #fff5f5; border-radius: 6px;">
//                             <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">CRITICAL</div>
//                             <div style="font-size: 24px; font-weight: 700; color: var(--danger-color);">${criticalVolumes.length}</div>
//                         </div>
//                         <div style="text-align: center; padding: 10px; background: #fffbeb; border-radius: 6px;">
//                             <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">WARNING</div>
//                             <div style="font-size: 24px; font-weight: 700; color: var(--warning-color);">${warningVolumes.length}</div>
//                         </div>
//                         <div style="text-align: center; padding: 10px; background: #f0fdf4; border-radius: 6px;">
//                             <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">AVG USAGE</div>
//                             <div style="font-size: 24px; font-weight: 700; color: var(--success-color);">${avgUsage.toFixed(1)}%</div>
//                         </div>
//                     </div>

//                     ${criticalVolumes.length > 0 ? `
//                         <div style="margin-bottom: 20px;">
//                             <h4 style="color: var(--danger-color); font-size: 14px; margin-bottom: 10px; font-weight: 600;">
//                                 <i class="fas fa-exclamation-circle"></i> Critical Usage (≥90%) - ${criticalVolumes.length} volumes
//                             </h4>
//                             <table class="detail-table">
//                                 <thead>
//                                     <tr>
//                                         <th>Name</th>
//                                         <th>VServer</th>
//                                         <th>Size</th>
//                                         <th>Available</th>
//                                         <th>Usage</th>
//                                         <th>State</th>
//                                     </tr>
//                                 </thead>
//                                 <tbody>
//                                     ${criticalVolumes.map(vol => `
//                                         <tr style="background: #fff5f5;">
//                                             <td><strong>${vol.name}</strong></td>
//                                             <td>${vol.vserver}</td>
//                                             <td>${vol.size}</td>
//                                             <td>${vol.available}</td>
//                                             <td>
//                                                 <span class="text-danger">
//                                                     <strong>${vol.used_percent}%</strong>
//                                                 </span>
//                                                 <div class="progress-bar-container" style="margin-top: 4px;">
//                                                     <div class="progress-bar critical" style="width: ${vol.used_percent}%"></div>
//                                                 </div>
//                                             </td>
//                                             <td>
//                                                 <span class="status-badge ${vol.state === 'online' ? 'online' : 'offline'}">
//                                                     ${vol.state}
//                                                 </span>
//                                             </td>
//                                         </tr>
//                                     `).join('')}
//                                 </tbody>
//                             </table>
//                         </div>
//                     ` : ''}

//                     ${warningVolumes.length > 0 ? `
//                         <div style="margin-bottom: 20px;">
//                             <h4 style="color: var(--warning-color); font-size: 14px; margin-bottom: 10px; font-weight: 600;">
//                                 <i class="fas fa-exclamation-triangle"></i> Warning Usage (80-89%) - ${warningVolumes.length} volumes
//                             </h4>
//                             <table class="detail-table">
//                                 <thead>
//                                     <tr>
//                                         <th>Name</th>
//                                         <th>VServer</th>
//                                         <th>Size</th>
//                                         <th>Available</th>
//                                         <th>Usage</th>
//                                         <th>State</th>
//                                     </tr>
//                                 </thead>
//                                 <tbody>
//                                     ${warningVolumes.map(vol => `
//                                         <tr style="background: #fffbeb;">
//                                             <td><strong>${vol.name}</strong></td>
//                                             <td>${vol.vserver}</td>
//                                             <td>${vol.size}</td>
//                                             <td>${vol.available}</td>
//                                             <td>
//                                                 <span class="text-warning">
//                                                     <strong>${vol.used_percent}%</strong>
//                                                 </span>
//                                                 <div class="progress-bar-container" style="margin-top: 4px;">
//                                                     <div class="progress-bar warning" style="width: ${vol.used_percent}%"></div>
//                                                 </div>
//                                             </td>
//                                             <td>
//                                                 <span class="status-badge ${vol.state === 'online' ? 'online' : 'offline'}">
//                                                     ${vol.state}
//                                                 </span>
//                                             </td>
//                                         </tr>
//                                     `).join('')}
//                                 </tbody>
//                             </table>
//                         </div>
//                     ` : ''}

//                     ${normalVolumes.length > 0 ? `
//                         <div>
//                             <h4 style="color: var(--success-color); font-size: 14px; margin-bottom: 10px; font-weight: 600;">
//                                 <i class="fas fa-check-circle"></i> Normal Usage (<80%) - ${normalVolumes.length} volumes
//                             </h4>
//                             <div style="max-height: 400px; overflow-y: auto; border-radius: 8px;">
//                                 <table class="detail-table">
//                                     <thead style="position: sticky; top: 0; z-index: 10;">
//                                         <tr>
//                                             <th>Name</th>
//                                             <th>VServer</th>
//                                             <th>Size</th>
//                                             <th>Available</th>
//                                             <th>Usage</th>
//                                             <th>State</th>
//                                         </tr>
//                                     </thead>
//                                     <tbody>
//                                         ${normalVolumes.map(vol => `
//                                             <tr>
//                                                 <td><strong>${vol.name}</strong></td>
//                                                 <td>${vol.vserver}</td>
//                                                 <td>${vol.size}</td>
//                                                 <td>${vol.available}</td>
//                                                 <td>
//                                                     <span class="text-success">
//                                                         <strong>${vol.used_percent}%</strong>
//                                                     </span>
//                                                     <div class="progress-bar-container" style="margin-top: 4px;">
//                                                         <div class="progress-bar" style="width: ${vol.used_percent}%"></div>
//                                                     </div>
//                                                 </td>
//                                                 <td>
//                                                     <span class="status-badge ${vol.state === 'online' ? 'online' : 'offline'}">
//                                                         ${vol.state}
//                                                     </span>
//                                                 </td>
//                                             </tr>
//                                         `).join('')}
//                                     </tbody>
//                                 </table>
//                             </div>
//                         </div>
//                     ` : ''}
//                 </div>
//             `;
//         } else {
//             detailHTML += `
//                 <div class="detail-section">
//                     <h3><i class="fas fa-folder"></i> Volumes</h3>
//                     <div class="empty-state">
//                         <i class="fas fa-inbox"></i>
//                         <p>No volume data available</p>
//                     </div>
//                 </div>
//             `;
//         }
//     } else {
//         detailHTML += `
//             <div class="detail-section">
//                 <h3><i class="fas fa-folder"></i> Volumes</h3>
//                 <div class="empty-state">
//                     <i class="fas fa-inbox"></i>
//                     <p>No volumes found</p>
//                 </div>
//             </div>
//         `;
//     }

//     contentElement.innerHTML = detailHTML;
//     modal.classList.add('active');
// }

// Show storage detail modal - COMPLETE FUNCTION
function showStorageDetail(storage) {
  const modal = document.getElementById("storageDetailModal");
  const nameElement = document.getElementById("storageDetailName");
  const contentElement = document.getElementById("storageDetailContent");

  nameElement.textContent = storage.name;

  // Format version text
  const versionText = storage.system_info?.version || "N/A";
  const versionDisplay =
    versionText.length > 50
      ? `<div class="version-text">${versionText}</div>`
      : `<span class="detail-value">${versionText}</span>`;

  // Storage type badge
  const storageType = storage.type || "netapp";
  const typeBadgeClass = storageType.toLowerCase();

  let detailHTML = `
        <div class="detail-section">
            <h3>
                <i class="fas fa-info-circle"></i> System Information
                <span class="storage-type-badge ${typeBadgeClass}" style="margin-left: 10px;">${storageType.toUpperCase()}</span>
            </h3>
            <div class="detail-grid">
                <div class="detail-item">
                    <span class="detail-label">Storage Name</span>
                    <span class="detail-value">${storage.name}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Hostname / IP</span>
                    <span class="detail-value" style="font-family: 'Courier New', monospace; color: var(--primary-color);">
                        <i class="fas fa-network-wired"></i> ${storage.hostname}
                    </span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Status</span>
                    <span class="status-badge online">
                        <i class="fas fa-check-circle"></i>
                        ${storage.status.toUpperCase()}
                    </span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Description</span>
                    <span class="detail-value">${
                      storage.description || "N/A"
                    }</span>
                </div>
                <div class="detail-item" style="grid-column: 1 / -1;">
                    <span class="detail-label">Version / System Info</span>
                    ${versionDisplay}
                </div>
            </div>
        </div>
        
        <div class="detail-section">
            <h3><i class="fas fa-hdd"></i> Disk Information</h3>
            <div class="detail-grid">
                <div class="detail-item">
                    <span class="detail-label">Total Disks</span>
                    <span class="detail-value">${
                      storage.disk_info?.total_disks || 0
                    }</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Healthy Disks</span>
                    <span class="detail-value text-success">
                        <i class="fas fa-check-circle"></i> ${
                          storage.disk_info?.healthy_disks || 0
                        }
                    </span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Failed Disks</span>
                    <span class="detail-value ${
                      (storage.disk_info?.failed_disks?.length || 0) > 0
                        ? "text-danger"
                        : ""
                    }">
                        ${
                          (storage.disk_info?.failed_disks?.length || 0) > 0
                            ? `<i class="fas fa-exclamation-circle"></i> ${storage.disk_info.failed_disks.length}`
                            : `<i class="fas fa-check-circle"></i> 0`
                        }
                    </span>
                </div>
                ${
                  storage.disk_info?.spare_disks
                    ? `
                    <div class="detail-item">
                        <span class="detail-label">Spare Disks</span>
                        <span class="detail-value text-warning">
                            <i class="fas fa-circle"></i> ${
                              storage.disk_info.spare_disks.length || 0
                            }
                        </span>
                    </div>
                `
                    : ""
                }
            </div>
            
            ${
              storage.disk_info?.failed_disks &&
              storage.disk_info.failed_disks.length > 0
                ? `
                <div style="margin-top: 15px;">
                    <div class="error-message">
                        <i class="fas fa-exclamation-triangle"></i>
                        <span><strong>Failed Disks:</strong> ${storage.disk_info.failed_disks
                          .map((d) => d.name)
                          .join(", ")}</span>
                    </div>
                </div>
            `
                : ""
            }
            
            ${
              storage.disk_info?.disk_types &&
              Object.keys(storage.disk_info.disk_types).length > 0
                ? `
                <div style="margin-top: 15px;">
                    <h4 style="font-size: 14px; margin-bottom: 10px; color: var(--text-secondary);">Disk Types</h4>
                    <div class="detail-grid" style="grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));">
                        ${Object.entries(storage.disk_info.disk_types)
                          .map(
                            ([type, count]) => `
                            <div class="detail-item">
                                <span class="detail-label">${type}</span>
                                <span class="detail-value">${count} disks</span>
                            </div>
                        `
                          )
                          .join("")}
                    </div>
                </div>
            `
                : ""
            }
            
            ${
              storage.disk_info?.disks && storage.disk_info.disks.length > 0
                ? `
                <div style="margin-top: 20px;">
                    <h4 style="font-size: 14px; margin-bottom: 10px; color: var(--text-secondary); display: flex; justify-content: space-between; align-items: center;">
                        <span><i class="fas fa-list"></i> All Disks (${
                          storage.disk_info.disks.length
                        })</span>
                        <div style="display: flex; gap: 10px; align-items: center;">
                            ${
                              storage.disk_info.spare_disks &&
                              storage.disk_info.spare_disks.length > 0
                                ? `
                                <span style="background: #fff3cd; color: #856404; padding: 5px 10px; border-radius: 4px; font-size: 11px; font-weight: 600;">
                                    <i class="fas fa-circle"></i> ${storage.disk_info.spare_disks.length} Spare
                                </span>
                            `
                                : ""
                            }
                            <button onclick='exportDiskDetailsToCSV(${JSON.stringify(
                              storage.name
                            )}, ${JSON.stringify(storage.disk_info.disks)})' 
                                    style="background: #10b981; color: white; border: none; padding: 5px 15px; border-radius: 4px; cursor: pointer; font-size: 12px;">
                                <i class="fas fa-download"></i> Export CSV
                            </button>
                            <button onclick="toggleDiskDetails()" 
                                    style="background: var(--primary-color); color: white; border: none; padding: 5px 15px; border-radius: 4px; cursor: pointer; font-size: 12px;">
                                <i class="fas fa-chevron-down" id="diskToggleIcon"></i> Show/Hide
                            </button>
                        </div>
                    </h4>
                    
                    ${
                      storage.disk_info.disk_by_aggregate &&
                      Object.keys(storage.disk_info.disk_by_aggregate).length >
                        0
                        ? `
                        <div style="margin-bottom: 15px; background: #f8f9fa; padding: 10px; border-radius: 6px;">
                            <strong style="font-size: 12px; color: var(--text-secondary);">Disks by Aggregate:</strong>
                            <div style="margin-top: 5px; display: flex; flex-wrap: wrap; gap: 10px;">
                                ${Object.entries(
                                  storage.disk_info.disk_by_aggregate
                                )
                                  .map(
                                    ([agg, count]) => `
                                    <span style="background: white; padding: 4px 10px; border-radius: 12px; font-size: 11px; border: 1px solid #dee2e6;">
                                        <strong>${agg}:</strong> ${count} disks
                                    </span>
                                `
                                  )
                                  .join("")}
                            </div>
                        </div>
                    `
                        : ""
                    }
                    
                    <div id="diskDetailsTable" style="display: none; max-height: 500px; overflow-y: auto; border-radius: 8px; margin-top: 10px;">
                        <table class="detail-table">
                            <thead style="position: sticky; top: 0; z-index: 10;">
                                <tr>
                                    <th>Disk</th>
                                    ${
                                      storage.type === "netapp"
                                        ? `
                                        <th>Shelf</th>
                                        <th>Bay</th>
                                    `
                                        : ""
                                    }
                                    <th>Type</th>
                                    <th>Size</th>
                                    ${
                                      storage.type === "netapp"
                                        ? `
                                        <th>Container Type</th>
                                        <th>Aggregate</th>
                                        <th>Owner</th>
                                    `
                                        : `
                                        <th>Model</th>
                                        <th>Serial Number</th>
                                        <th>Firmware</th>
                                    `
                                    }
                                    <th>State</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${storage.disk_info.disks
                                  .map((disk) => {
                                    const stateClass =
                                      disk.state === "online"
                                        ? "text-success"
                                        : disk.state === "spare"
                                        ? "text-warning"
                                        : "text-danger";
                                    const stateIcon =
                                      disk.state === "online"
                                        ? "fa-check-circle"
                                        : disk.state === "spare"
                                        ? "fa-circle"
                                        : "fa-exclamation-circle";

                                    const containerBg =
                                      disk.container_type === "spare"
                                        ? "#fff3cd"
                                        : disk.container_type === "aggregate"
                                        ? "#d1ecf1"
                                        : "#f8f9fa";

                                    const rowBg =
                                      disk.state === "spare"
                                        ? "#fffbeb"
                                        : disk.state !== "online"
                                        ? "#fff5f5"
                                        : "";

                                    if (storage.type === "netapp") {
                                      return `
                                            <tr style="background: ${rowBg}">
                                                <td><strong style="font-family: 'Courier New', monospace; font-size: 11px;">${
                                                  disk.name
                                                }</strong></td>
                                                <td style="text-align: center;">${
                                                  disk.shelf || "-"
                                                }</td>
                                                <td style="text-align: center;">${
                                                  disk.bay || "-"
                                                }</td>
                                                <td>
                                                    <span style="background: #e3f2fd; color: #1976d2; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 600;">
                                                        ${disk.type || "DISK"}
                                                    </span>
                                                </td>
                                                <td><strong>${
                                                  disk.size || "N/A"
                                                }</strong></td>
                                                <td>
                                                    <span style="background: ${containerBg}; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 600;">
                                                        ${
                                                          disk.container_type ||
                                                          "unknown"
                                                        }
                                                    </span>
                                                </td>
                                                <td style="font-size: 11px;">${
                                                  disk.aggregate || "N/A"
                                                }</td>
                                                <td style="font-size: 11px;">${
                                                  disk.owner || "N/A"
                                                }</td>
                                                <td>
                                                    <span class="${stateClass}">
                                                        <i class="fas ${stateIcon}"></i>
                                                        <strong>${disk.state.toUpperCase()}</strong>
                                                    </span>
                                                </td>
                                            </tr>
                                        `;
                                    } else {
                                      return `
                                            <tr style="background: ${rowBg}">
                                                <td><strong>${
                                                  disk.name
                                                }</strong></td>
                                                <td>
                                                    <span style="background: #e3f2fd; color: #1976d2; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 600;">
                                                        ${disk.type || "DISK"}
                                                    </span>
                                                </td>
                                                <td>${disk.size || "N/A"}</td>
                                                <td style="font-size: 11px; max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${
                                                  disk.model || "N/A"
                                                }">${disk.model || "N/A"}</td>
                                                <td style="font-family: 'Courier New', monospace; font-size: 11px;">${
                                                  disk.serial || "N/A"
                                                }</td>
                                                <td style="font-size: 11px;">${
                                                  disk.firmware || "N/A"
                                                }</td>
                                                <td>
                                                    <span class="${stateClass}">
                                                        <i class="fas ${stateIcon}"></i>
                                                        <strong>${disk.state.toUpperCase()}</strong>
                                                    </span>
                                                </td>
                                            </tr>
                                        `;
                                    }
                                  })
                                  .join("")}
                            </tbody>
                        </table>
                    </div>
                </div>
            `
                : ""
            }
        </div>
    `;

  // Aggregates section
  if (storage.aggregates && storage.aggregates.length > 0) {
    const validAggregates = storage.aggregates.filter(
      (agg) =>
        agg.name && agg.name !== "Error:" && agg.size && agg.size !== "invalid"
    );

    if (validAggregates.length > 0) {
      detailHTML += `
                <div class="detail-section">
                    <h3><i class="fas fa-layer-group"></i> Aggregates / Pools</h3>
                    <table class="detail-table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>Size</th>
                                <th>Available</th>
                                <th>Usage</th>
                                <th>State</th>
                                ${
                                  storage.type === "netapp"
                                    ? "<th>RAID Status</th><th>Node</th>"
                                    : ""
                                }
                            </tr>
                        </thead>
                        <tbody>
                            ${validAggregates
                              .map(
                                (agg) => `
                                <tr>
                                    <td><strong>${agg.name}</strong></td>
                                    <td>${agg.size}</td>
                                    <td>${agg.available}</td>
                                    <td>
                                        <span class="${
                                          agg.used_percent >= 90
                                            ? "text-danger"
                                            : agg.used_percent >= 80
                                            ? "text-warning"
                                            : "text-success"
                                        }">
                                            <strong>${
                                              agg.used_percent
                                            }%</strong>
                                        </span>
                                        <div class="progress-bar-container" style="margin-top: 4px;">
                                            <div class="progress-bar ${
                                              agg.used_percent >= 90
                                                ? "critical"
                                                : agg.used_percent >= 80
                                                ? "warning"
                                                : ""
                                            }" 
                                                 style="width: ${
                                                   agg.used_percent
                                                 }%"></div>
                                        </div>
                                    </td>
                                    <td>
                                        <span class="status-badge ${
                                          agg.state === "online"
                                            ? "online"
                                            : "offline"
                                        }">
                                            ${agg.state}
                                        </span>
                                    </td>
                                    ${
                                      storage.type === "netapp"
                                        ? `
                                        <td style="font-size: 11px;">
                                            <span style="background: ${
                                              agg.raid_status === "normal" ||
                                              agg.raid_status?.includes(
                                                "normal"
                                              )
                                                ? "#d4edda"
                                                : "#f8d7da"
                                            }; padding: 2px 6px; border-radius: 4px;">
                                                ${agg.raid_status || "N/A"}
                                            </span>
                                        </td>
                                        <td style="font-size: 11px;">${
                                          agg.nodes || "N/A"
                                        }</td>
                                    `
                                        : ""
                                    }
                                </tr>
                            `
                              )
                              .join("")}
                        </tbody>
                    </table>
                </div>
            `;
    } else {
      detailHTML += `
                <div class="detail-section">
                    <h3><i class="fas fa-layer-group"></i> Aggregates / Pools</h3>
                    <div class="empty-state">
                        <i class="fas fa-inbox"></i>
                        <p>No aggregate data available</p>
                    </div>
                </div>
            `;
    }
  }

  // Volumes section
  // Volumes section - REPLACE THE ENTIRE SECTION
  if (storage.volumes && storage.volumes.length > 0) {
    const validVolumes = storage.volumes.filter(
      (vol) =>
        vol.name && vol.size && vol.size !== "invalid" && vol.size !== "N/A"
    );

    if (validVolumes.length > 0) {
      const sortedVolumes = [...validVolumes].sort(
        (a, b) => (b.used_percent || 0) - (a.used_percent || 0)
      );

      const criticalVolumes = sortedVolumes.filter(
        (v) => (v.used_percent || 0) >= 90
      );
      const warningVolumes = sortedVolumes.filter(
        (v) => (v.used_percent || 0) >= 80 && (v.used_percent || 0) < 90
      );
      const normalVolumes = sortedVolumes.filter(
        (v) => (v.used_percent || 0) < 80
      );

      // Calculate total size with better error handling
      const totalSize = validVolumes.reduce((sum, vol) => {
        try {
          const sizeStr = (vol.size || "0GB").toString().trim();
          const match = sizeStr.match(/^([\d.]+)\s*([A-Za-z]+)$/);

          if (match) {
            const size = parseFloat(match[1]);
            const unit = match[2].toUpperCase();

            if (!isNaN(size) && size > 0) {
              let multiplier = 1;
              switch (unit) {
                case "TB":
                  multiplier = 1;
                  break;
                case "GB":
                  multiplier = 0.001;
                  break;
                case "MB":
                  multiplier = 0.000001;
                  break;
                case "PB":
                  multiplier = 1000;
                  break;
                default:
                  multiplier = 0.001; // Default to GB
              }
              return sum + size * multiplier;
            }
          }
        } catch (e) {
          console.warn("Error parsing volume size:", vol.name, vol.size, e);
        }
        return sum;
      }, 0);

      const avgUsage =
        validVolumes.length > 0
          ? validVolumes.reduce(
              (sum, vol) => sum + (parseFloat(vol.used_percent) || 0),
              0
            ) / validVolumes.length
          : 0;

      // Format total size
      let totalSizeDisplay = "0 TB";
      if (!isNaN(totalSize) && totalSize > 0) {
        if (totalSize >= 1000) {
          totalSizeDisplay = `${(totalSize / 1024).toFixed(2)} PB`;
        } else if (totalSize >= 1) {
          totalSizeDisplay = `${totalSize.toFixed(2)} TB`;
        } else if (totalSize >= 0.001) {
          totalSizeDisplay = `${(totalSize * 1024).toFixed(2)} GB`;
        } else {
          totalSizeDisplay = `${(totalSize * 1024 * 1024).toFixed(2)} MB`;
        }
      }

      detailHTML += `
            <div class="detail-section">
                <h3>
                    <i class="fas fa-folder"></i> Volumes 
                    <span style="font-weight: normal; font-size: 14px; color: var(--text-secondary);">
                        (${validVolumes.length} total - ${totalSizeDisplay})
                    </span>
                </h3>
                
                <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-bottom: 20px; background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05);">
                    <div style="text-align: center; padding: 10px; background: #f8f9fa; border-radius: 6px;">
                        <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">TOTAL VOLUMES</div>
                        <div style="font-size: 24px; font-weight: 700; color: var(--primary-color);">${
                          validVolumes.length
                        }</div>
                    </div>
                    <div style="text-align: center; padding: 10px; background: #fff5f5; border-radius: 6px;">
                        <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">CRITICAL</div>
                        <div style="font-size: 24px; font-weight: 700; color: var(--danger-color);">${
                          criticalVolumes.length
                        }</div>
                    </div>
                    <div style="text-align: center; padding: 10px; background: #fffbeb; border-radius: 6px;">
                        <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">WARNING</div>
                        <div style="font-size: 24px; font-weight: 700; color: var(--warning-color);">${
                          warningVolumes.length
                        }</div>
                    </div>
                    <div style="text-align: center; padding: 10px; background: #f0fdf4; border-radius: 6px;">
                        <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 5px; font-weight: 600;">AVG USAGE</div>
                        <div style="font-size: 24px; font-weight: 700; color: var(--success-color);">${avgUsage.toFixed(
                          1
                        )}%</div>
                    </div>
                </div>
                
                ${
                  criticalVolumes.length > 0
                    ? `
                    <div style="margin-bottom: 20px;">
                        <h4 style="color: var(--danger-color); font-size: 14px; margin-bottom: 10px; font-weight: 600;">
                            <i class="fas fa-exclamation-circle"></i> Critical Usage (≥90%) - ${
                              criticalVolumes.length
                            } volumes
                        </h4>
                        <table class="detail-table">
                            <thead>
                                <tr>
                                    <th>Name</th>
                                    <th>VServer</th>
                                    ${
                                      storage.type === "netapp"
                                        ? "<th>Aggregate</th><th>Type</th>"
                                        : ""
                                    }
                                    <th>Size</th>
                                    <th>Available</th>
                                    <th>Usage</th>
                                    <th>State</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${criticalVolumes
                                  .map(
                                    (vol) => `
                                    <tr style="background: #fff5f5;">
                                        <td><strong>${vol.name}</strong></td>
                                        <td>${vol.vserver || "default"}</td>
                                        ${
                                          storage.type === "netapp"
                                            ? `
                                            <td style="font-size: 11px; color: var(--primary-color);">${
                                              vol.aggregate || "N/A"
                                            }</td>
                                            <td><span style="background: #e3f2fd; padding: 2px 6px; border-radius: 4px; font-size: 10px;">${
                                              vol.type || "RW"
                                            }</span></td>
                                        `
                                            : ""
                                        }
                                        <td>${vol.size || "N/A"}</td>
                                        <td>${vol.available || "N/A"}</td>
                                        <td>
                                            <span class="text-danger">
                                                <strong>${
                                                  vol.used_percent || 0
                                                }%</strong>
                                            </span>
                                            <div class="progress-bar-container" style="margin-top: 4px;">
                                                <div class="progress-bar critical" style="width: ${
                                                  vol.used_percent || 0
                                                }%"></div>
                                            </div>
                                        </td>
                                        <td>
                                            <span class="status-badge ${
                                              vol.state === "online"
                                                ? "online"
                                                : "offline"
                                            }">
                                                ${vol.state || "unknown"}
                                            </span>
                                        </td>
                                    </tr>
                                `
                                  )
                                  .join("")}
                            </tbody>
                        </table>
                    </div>
                `
                    : ""
                }
                
                ${
                  warningVolumes.length > 0
                    ? `
                    <div style="margin-bottom: 20px;">
                        <h4 style="color: var(--warning-color); font-size: 14px; margin-bottom: 10px; font-weight: 600;">
                            <i class="fas fa-exclamation-triangle"></i> Warning Usage (80-89%) - ${
                              warningVolumes.length
                            } volumes
                        </h4>
                        <table class="detail-table">
                            <thead>
                                <tr>
                                    <th>Name</th>
                                    <th>VServer</th>
                                    ${
                                      storage.type === "netapp"
                                        ? "<th>Aggregate</th><th>Type</th>"
                                        : ""
                                    }
                                    <th>Size</th>
                                    <th>Available</th>
                                    <th>Usage</th>
                                    <th>State</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${warningVolumes
                                  .map(
                                    (vol) => `
                                    <tr style="background: #fffbeb;">
                                        <td><strong>${vol.name}</strong></td>
                                        <td>${vol.vserver || "default"}</td>
                                        ${
                                          storage.type === "netapp"
                                            ? `
                                            <td style="font-size: 11px; color: var(--primary-color);">${
                                              vol.aggregate || "N/A"
                                            }</td>
                                            <td><span style="background: #e3f2fd; padding: 2px 6px; border-radius: 4px; font-size: 10px;">${
                                              vol.type || "RW"
                                            }</span></td>
                                        `
                                            : ""
                                        }
                                        <td>${vol.size || "N/A"}</td>
                                        <td>${vol.available || "N/A"}</td>
                                        <td>
                                            <span class="text-warning">
                                                <strong>${
                                                  vol.used_percent || 0
                                                }%</strong>
                                            </span>
                                            <div class="progress-bar-container" style="margin-top: 4px;">
                                                <div class="progress-bar warning" style="width: ${
                                                  vol.used_percent || 0
                                                }%"></div>
                                            </div>
                                        </td>
                                        <td>
                                            <span class="status-badge ${
                                              vol.state === "online"
                                                ? "online"
                                                : "offline"
                                            }">
                                                ${vol.state || "unknown"}
                                            </span>
                                        </td>
                                    </tr>
                                `
                                  )
                                  .join("")}
                            </tbody>
                        </table>
                    </div>
                `
                    : ""
                }
                
                ${
                  normalVolumes.length > 0
                    ? `
                    <div>
                        <h4 style="color: var(--success-color); font-size: 14px; margin-bottom: 10px; font-weight: 600;">
                            <i class="fas fa-check-circle"></i> Normal Usage (<80%) - ${
                              normalVolumes.length
                            } volumes
                        </h4>
                        <div style="max-height: 400px; overflow-y: auto; border-radius: 8px;">
                            <table class="detail-table">
                                <thead style="position: sticky; top: 0; z-index: 10;">
                                    <tr>
                                        <th>Name</th>
                                        <th>VServer</th>
                                        ${
                                          storage.type === "netapp"
                                            ? "<th>Aggregate</th><th>Type</th>"
                                            : ""
                                        }
                                        <th>Size</th>
                                        <th>Available</th>
                                        <th>Usage</th>
                                        <th>State</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${normalVolumes
                                      .map(
                                        (vol) => `
                                        <tr>
                                            <td><strong>${
                                              vol.name
                                            }</strong></td>
                                            <td>${vol.vserver || "default"}</td>
                                            ${
                                              storage.type === "netapp"
                                                ? `
                                                <td style="font-size: 11px; color: var(--primary-color);">${
                                                  vol.aggregate || "N/A"
                                                }</td>
                                                <td><span style="background: #e3f2fd; padding: 2px 6px; border-radius: 4px; font-size: 10px;">${
                                                  vol.type || "RW"
                                                }</span></td>
                                            `
                                                : ""
                                            }
                                            <td>${vol.size || "N/A"}</td>
                                            <td>${vol.available || "N/A"}</td>
                                            <td>
                                                <span class="text-success">
                                                    <strong>${
                                                      vol.used_percent || 0
                                                    }%</strong>
                                                </span>
                                                <div class="progress-bar-container" style="margin-top: 4px;">
                                                    <div class="progress-bar" style="width: ${
                                                      vol.used_percent || 0
                                                    }%"></div>
                                                </div>
                                            </td>
                                            <td>
                                                <span class="status-badge ${
                                                  vol.state === "online"
                                                    ? "online"
                                                    : "offline"
                                                }">
                                                    ${vol.state || "unknown"}
                                                </span>
                                            </td>
                                        </tr>
                                    `
                                      )
                                      .join("")}
                                </tbody>
                            </table>
                        </div>
                    </div>
                `
                    : ""
                }
            </div>
        `;
    } else {
      detailHTML += `
            <div class="detail-section">
                <h3><i class="fas fa-folder"></i> Volumes</h3>
                <div class="empty-state">
                    <i class="fas fa-inbox"></i>
                    <p>No volume data available</p>
                </div>
            </div>
        `;
    }
  } else {
    detailHTML += `
        <div class="detail-section">
            <h3><i class="fas fa-folder"></i> Volumes</h3>
            <div class="empty-state">
                <i class="fas fa-inbox"></i>
                <p>No volumes found</p>
            </div>
        </div>
    `;
  }

  contentElement.innerHTML = detailHTML;
  modal.classList.add("active");
}

// Toggle disk details visibility
function toggleDiskDetails() {
  const table = document.getElementById("diskDetailsTable");
  const icon = document.getElementById("diskToggleIcon");

  if (table.style.display === "none") {
    table.style.display = "block";
    icon.className = "fas fa-chevron-up";
  } else {
    table.style.display = "none";
    icon.className = "fas fa-chevron-down";
  }
}

// Export disk details to CSV
function exportDiskDetailsToCSV(storageName, disks) {
  // Determine headers based on first disk's properties
  const sampleDisk = disks[0] || {};
  const hasNetAppFields = "shelf" in sampleDisk && "bay" in sampleDisk;

  const headers = hasNetAppFields
    ? [
        "Disk",
        "Shelf",
        "Bay",
        "Type",
        "Size",
        "Container Type",
        "Aggregate",
        "Owner",
        "State",
      ]
    : ["Disk", "Model", "Type", "Size", "Serial Number", "Firmware", "State"];

  const rows = disks.map((disk) => {
    if (hasNetAppFields) {
      return [
        disk.name,
        disk.shelf || "-",
        disk.bay || "-",
        disk.type || "DISK",
        disk.size || "N/A",
        disk.container_type || "unknown",
        disk.aggregate || "N/A",
        disk.owner || "N/A",
        disk.state,
      ];
    } else {
      return [
        disk.name,
        disk.model || "N/A",
        disk.type || "DISK",
        disk.size || "N/A",
        disk.serial || "N/A",
        disk.firmware || "N/A",
        disk.state,
      ];
    }
  });

  let csvContent = headers.join(",") + "\n";
  rows.forEach((row) => {
    csvContent += row.map((cell) => `"${cell}"`).join(",") + "\n";
  });

  const blob = new Blob([csvContent], { type: "text/csv" });
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${storageName}_disks_${
    new Date().toISOString().split("T")[0]
  }.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(url);
}

// Update alert banner
function updateAlertBanner(summary) {
    const banner = document.getElementById('alertBanner');
    const criticalCount = document.getElementById('criticalCount');
    const warningCount = document.getElementById('warningCount');
    
    if (!banner || !criticalCount || !warningCount) {
        console.warn('Alert banner elements not found');
        return;
    }
    
    const critical = summary?.CRITICAL || 0;
    const warning = summary?.WARNING || 0;
    
    criticalCount.textContent = critical;
    warningCount.textContent = warning;
    
    if (critical > 0 || warning > 0) {
        banner.style.display = 'block';
    } else {
        banner.style.display = 'none';
    }
}


// Show alerts modal
function showAlertsModal() {
  const modal = document.getElementById("alertsModal");
  const alertsList = document.getElementById("alertsList");

  if (alertsData.length === 0) {
    alertsList.innerHTML =
      '<p style="text-align: center; color: var(--text-secondary);">No active alerts</p>';
  } else {
    alertsList.innerHTML = alertsData
      .map(
        (alert) => `
            <div class="alert-item ${alert.severity.toLowerCase()}">
                <div class="alert-info">
                    <div class="alert-title">
                        <i class="fas ${
                          alert.severity === "CRITICAL"
                            ? "fa-exclamation-circle"
                            : "fa-exclamation-triangle"
                        }"></i>
                        ${alert.storage} - ${alert.component}
                    </div>
                    <div class="alert-message">${alert.message}</div>
                    <div class="alert-time">${new Date(
                      alert.timestamp
                    ).toLocaleString()}</div>
                </div>
            </div>
        `
      )
      .join("");
  }

  modal.classList.add("active");
}

// Update last update time
function updateLastUpdateTime() {
  const now = new Date();
  const timeString = now.toLocaleTimeString();
  document.getElementById("lastUpdateTime").textContent = timeString;
}

// Auto-refresh
function startAutoRefresh() {
  if (autoRefreshInterval) {
    clearInterval(autoRefreshInterval);
  }

  autoRefreshInterval = setInterval(() => {
    loadDashboardData();
  }, REFRESH_INTERVAL);

  document.getElementById("autoRefreshStatus").textContent = "Enabled";
}

// Show loading state
function showLoading(isLoading) {
  const refreshBtn = document.getElementById("refreshBtn");
  if (isLoading) {
    refreshBtn.disabled = true;
    refreshBtn.innerHTML = '<div class="spinner"></div> Loading...';
  } else {
    refreshBtn.disabled = false;
    refreshBtn.innerHTML = '<i class="fas fa-sync-alt"></i> Refresh';
  }
}
