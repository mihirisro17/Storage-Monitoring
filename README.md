# 🗄️ Storage Monitoring Dashboard

A real-time web-based monitoring dashboard for **NetApp** and **Infortrend** storage systems. Collects data via SSH, displays disk/volume/aggregate health, generates alerts, and supports full CRUD management of storage configurations.

---

## 📸 Features

- 🔴 **Real-time Monitoring** — Auto-refresh every 5 minutes
- 💾 **Multi-Storage Support** — NetApp (NLSAS/SSD), Infortrend (SAN/NAS), Fusion
- 📊 **Detailed Metrics** — Disks, Volumes, Aggregates, Usage %
- 🚨 **Alert System** — Critical (≥95%) and Warning (≥80%) threshold alerts
- ⚙️ **CRUD Management** — Add, Edit, Delete, Enable/Disable storage systems
- 🔌 **Connection Testing** — Verify SSH credentials before saving
- 📥 **CSV Export** — Export disk details to CSV
- 💡 **Auto Config Backup** — Backs up config.yaml before every change

---

## 🏗️ Project Structure

```text
monitoring_storage/
├── app.py # Main Flask application
├── config.yaml # Storage configuration
├── storage_factory.py # Storage client factory
│
├── storage_clients/
│ ├── netapp_client.py # NetApp SSH client
│ └── infortrend_client.py # Infortrend SSH client
│
├── utils/
│ ├── ssh_handler.py # SSH connection handler
│ ├── alert_manager.py # Alert generation & management
│ └── config_manager.py # CRUD config operations
│
├── static/
│ ├── css/
│ │ └── style.css # Dashboard styles
│ └── js/
│ ├── dashboard.js # Main dashboard logic
│ └── storage-management.js # CRUD management UI
│
├── templates/
│ └── index.html # Dashboard HTML template
│
└── config/
└── backups/ # Auto config backups
```

---

## ⚙️ Requirements

### System Requirements

- Python 3.10+
- SSH access to all storage systems
- Network access to storage IPs

### Python Dependencies

```bash
pip install flask flask-cors apscheduler paramiko pyyaml
```

Or install from requirements file:

```bash
pip install -r requirements.txt
```

### requirements.txt

```text
flask>=2.3.0
flask-cors>=4.0.0
apscheduler>=3.10.0
paramiko>=3.3.1
pyyaml>=6.0.1
```

---

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/monitoring_storage.git
cd monitoring_storage
```

### 2. Create Virtual Environment

```bash
python -m venv flask_env
source flask_env/bin/activate        # Linux/macOS
flask_env\Scripts\activate           # Windows
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Storage Systems

Edit `config.yaml`:

```yaml
app:
  host: "0.0.0.0"
  port: 8080
  debug: false
  base_path: "/monitoring/storage"

collection_interval: 300 # seconds (5 minutes)

alerts:
  disk_usage_threshold: 80
  volume_usage_threshold: 80
  aggregate_usage_threshold: 80
  disk_failure_threshold: 1

storages:
  - name: "FAS(NLSAS)"
    type: "netapp"
    hostname: "192.168.1.17"
    port: 22
    username: "admin"
    password: "your_password"
    ssh_key_path: null
    enabled: true
    description: "Primary Production Storage"

  - name: "AFF (SSD)"
    type: "netapp"
    hostname: "192.168.1.11"
    port: 22
    username: "admin"
    password: "your_password"
    ssh_key_path: null
    enabled: true
    description: "Secondary Production Storage"

  - name: "Infortrend-SAN-01"
    type: "infortrend"
    hostname: "192.168.1.10"
    port: 22
    username: "admin"
    password: "your_password"
    ssh_key_path: null
    enabled: true
    description: "Infortrend SAN Storage"

  - name: "Infortrend-NAS-07"
    type: "infortrend"
    hostname: "192.168.1.110"
    port: 22
    username: "admin"
    password: "your_password"
    ssh_key_path: null
    enabled: false # Disabled - won't be monitored
    description: "Infortrend NAS Storage"
```

### 5. Run the Application

```bash
python app.py
```

Access the dashboard at:

```text
http://<your-server-ip>:8080/monitoring/storage/
```

---

## 🔧 Configuration Reference

### Storage Types

| Type         | Description              | SSH Commands Used                               |
| ------------ | ------------------------ | ----------------------------------------------- |
| `netapp`     | NetApp ONTAP (NLSAS/SSD) | `disk show`, `aggr show`, `vol show`, `version` |
| `infortrend` | Infortrend SAN/NAS       | `ShowPd`, `ShowLV`, `ShowSys`                   |
| `fusion`     | Fusion Storage           | Custom commands                                 |

### Alert Thresholds

| Alert                       | Default | Description                |
| --------------------------- | ------- | -------------------------- |
| `disk_usage_threshold`      | 80%     | Disk usage warning         |
| `volume_usage_threshold`    | 80%     | Volume usage warning       |
| `aggregate_usage_threshold` | 80%     | Aggregate usage warning    |
| ≥95% any metric             | —       | Auto-escalates to Critical |

### Storage Config Fields

| Field          | Required | Default | Description               |
| -------------- | -------- | ------- | ------------------------- |
| `name`         | ✅       | —       | Unique storage name       |
| `type`         | ✅       | —       | `netapp`, `infortrend`    |
| `hostname`     | ✅       | —       | IP address or hostname    |
| `port`         | ❌       | `22`    | SSH port                  |
| `username`     | ✅       | —       | SSH username              |
| `password`     | ✅\*     | `null`  | SSH password              |
| `ssh_key_path` | ✅\*     | `null`  | Path to SSH private key   |
| `enabled`      | ❌       | `true`  | Enable/disable monitoring |
| `description`  | ❌       | `""`    | Storage description       |
| `timeout`      | ❌       | `30`    | SSH timeout (seconds)     |

> \*Either `password` or `ssh_key_path` must be provided.

---

## 📡 API Reference

### Storage Data

| Method | Endpoint              | Description                    |
| ------ | --------------------- | ------------------------------ |
| `GET`  | `/api/storages`       | Get all monitored storage data |
| `GET`  | `/api/storage/<name>` | Get specific storage data      |
| `POST` | `/api/refresh`        | Manually trigger data refresh  |
| `GET`  | `/api/health`         | Application health check       |

### Alert Management

| Method   | Endpoint           | Description           |
| -------- | ------------------ | --------------------- |
| `GET`    | `/api/alerts`      | Get all active alerts |
| `DELETE` | `/api/alerts/<id>` | Clear specific alert  |

### Storage CRUD Management

| Method   | Endpoint                             | Description               |
| -------- | ------------------------------------ | ------------------------- |
| `GET`    | `/api/storages/config`               | List all storage configs  |
| `GET`    | `/api/storages/config/<name>`        | Get single storage config |
| `POST`   | `/api/storages/config`               | Create new storage        |
| `PUT`    | `/api/storages/config/<name>`        | Update existing storage   |
| `DELETE` | `/api/storages/config/<name>`        | Delete storage            |
| `POST`   | `/api/storages/config/<name>/toggle` | Enable/disable storage    |
| `POST`   | `/api/storages/test-connection`      | Test SSH connection       |

### Debug

| Method | Endpoint            | Description                    |
| ------ | ------------------- | ------------------------------ |
| `GET`  | `/api/debug/<name>` | Get raw SSH output for storage |

### Example API Calls

```bash
# Get all storages
curl http://localhost:8080/monitoring/storage/api/storages

# Create new storage
curl -X POST http://localhost:8080/monitoring/storage/api/storages/config \
  -H "Content-Type: application/json" \
  -d '{
    "name": "New-NetApp-01",
    "type": "netapp",
    "hostname": "192.168.2.200",
    "port": 22,
    "username": "admin",
    "password": "password123",
    "enabled": true,
    "description": "New Production Storage"
  }'

# Toggle storage (disable)
curl -X POST http://localhost:8080/monitoring/storage/api/storages/config/New-NetApp-01/toggle \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'

# Delete storage
curl -X DELETE http://localhost:8080/monitoring/storage/api/storages/config/New-NetApp-01

# Test connection
curl -X POST http://localhost:8080/monitoring/storage/api/storages/test-connection \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test",
    "type": "netapp",
    "hostname": "192.168.1.210",
    "username": "admin",
    "password": "password123",
    "port": 22
  }'
```

---

## 🖥️ Dashboard Overview

### Summary Cards

- **Storage Systems** — Total and online count
- **Total Disks** — Total and healthy disk count
- **Total Volumes** — Count and total capacity (TB/PB)
- **Used Storage** — Used capacity and average usage %
- **Active Alerts** — Critical and warning alert count

### Storage Cards

Each storage card shows:

- Storage name, type, hostname
- Online/Offline status
- Disk health (healthy/total)
- Volume count
- Aggregate count
- Average usage with color-coded progress bar:
  - 🟢 Green — < 80%
  - 🟡 Yellow — 80–89%
  - 🔴 Red — ≥ 90%

### Storage Detail Modal

Click any storage card to view:

- **System Information** — Version, hostname, status
- **Disk Information** — All disks with shelf/bay/type/state
  - Export disk list to CSV
  - Show/hide disk table toggle
- **Aggregates** — Size, available, usage, RAID status, node
- **Volumes** — Grouped by Critical / Warning / Normal usage

---

## 🚨 Alert System

Alerts are generated automatically during each collection cycle.

| Severity        | Condition                 |
| --------------- | ------------------------- |
| 🔴 **Critical** | Any metric ≥ 95% full     |
| 🟡 **Warning**  | Any metric ≥ 80% full     |
| 🔴 **Critical** | Any disk failure detected |

- Alerts **clear and regenerate** on every collection cycle (no accumulation)
- Duplicate alerts are suppressed within a single cycle
- Alert banner appears at the top of dashboard when alerts are active

---

## ⚙️ Storage Management (CRUD)

Click **"Manage Storage"** in the header to:

### Add New Storage

- Fill in name, type, hostname, credentials
- Test connection before saving
- Auto-reloads monitoring after save

### Edit Storage

- Modify any field except name
- Leave password blank to keep existing
- Changes take effect immediately

### Enable / Disable Storage

- Toggle monitoring without deleting config
- Disabled storages are hidden from dashboard

### Delete Storage

- Permanently removes from config.yaml
- Auto-backup created before deletion

---

## 🔒 Security Notes

- Passwords are **never exposed** in API responses (shown as `***HIDDEN***`)
- SSH connections are closed immediately after data collection
- Config backups are stored in `config/backups/` (last 10 kept)
- Consider using `ssh_key_path` instead of passwords for production

---

## 🛠️ Troubleshooting

### Static Files Not Loading (404)

Ensure static files are mounted at root:

```python
app.mount("/static", StaticFiles(directory="static"), name="static")
```

Use `/static/css/style.css` in HTML (not `{{ base_path }}/static/...`).

### Disk Count Shows 0

Check SSH output format. Run debug endpoint:

```bash
curl http://localhost:8080/monitoring/storage/api/debug/<storage_name>
```

### Volume Size Shows "-- GB"

Ensure `updateSummaryCards()` is called (not `updateOverview()`). Check that volume `size` field matches format `15.32TB` or `471.9GB`.

### Alerts Keep Accumulating

Ensure `alert_manager.clear_alerts()` is called at the start of `collect_all_storage_data()`.

### Connection Refused

- Verify SSH credentials in `config.yaml`
- Check firewall rules for port 22
- Test manually: `ssh admin@<storage-ip>`

## 🔄 Auto Refresh

- Dashboard auto-refreshes every **60 seconds** (frontend)
- Backend data collection runs every **300 seconds** (5 minutes)
- Manual refresh available via **Refresh** button
- Manual backend refresh via `POST /api/refresh`

To change intervals:

```yaml
# config.yaml
collection_interval: 180 # 3 minutes
```

```javascript
// dashboard.js
const REFRESH_INTERVAL = 30000; // 30 seconds frontend refresh
```

---

## 👥 Authors

- Developed by **VEDAS Team**
- Maintained by **SAC, ISRO**

---

## 📄 License

Internal use only — ISRO/SAC © 2026
