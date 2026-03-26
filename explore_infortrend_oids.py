from utils.snmp_handler import SNMPHandler

handler = SNMPHandler('192.168.2.116', 'public')

print("=" * 70)
print("EXPLORING INFORTREND SNMP STRUCTURE")
print("=" * 70)

# Disk Table - explore structure
print("\n1. DISK TABLE STRUCTURE (first 3 disks):")
print("-" * 70)

disk_results = handler.walk('1.3.6.1.4.1.1714.1.1.5', max_time=20)

# Group by disk index
disk_data = {}
for oid, value in disk_results:
    # Parse OID: 1.3.6.1.4.1.1714.1.1.5.1.COLUMN.DISKINDEX
    parts = oid.replace('iso.', '').split('.')
    if len(parts) >= 13:
        column = parts[-2]
        disk_idx = parts[-1]
        
        if disk_idx not in disk_data:
            disk_data[disk_idx] = {}
        disk_data[disk_idx][column] = value

# Show first 3 disks
for idx in sorted(disk_data.keys())[:3]:
    print(f"\nDisk {idx}:")
    for col, val in sorted(disk_data[idx].items()):
        print(f"  Column {col}: {val}")

print(f"\nTotal disks found: {len(disk_data)}")

# RAID Table
print("\n" + "=" * 70)
print("2. RAID TABLE STRUCTURE (first 3 RAID sets):")
print("-" * 70)

raid_results = handler.walk('1.3.6.1.4.1.1714.1.1.8', max_time=15)

raid_data = {}
for oid, value in raid_results:
    parts = oid.replace('iso.', '').split('.')
    if len(parts) >= 13:
        column = parts[-2]
        raid_idx = parts[-1]
        
        if raid_idx not in raid_data:
            raid_data[raid_idx] = {}
        raid_data[raid_idx][column] = value

for idx in sorted(raid_data.keys())[:3]:
    print(f"\nRAID {idx}:")
    for col, val in sorted(raid_data[idx].items()):
        print(f"  Column {col}: {val}")

print(f"\nTotal RAID sets found: {len(raid_data)}")

# Try to find LUN/Volume info in different locations
print("\n" + "=" * 70)
print("3. SEARCHING FOR VOLUMES/LUNS:")
print("-" * 70)

volume_oids = [
    '1.3.6.1.4.1.1714.1.1.6',  # Alternative volume table
    '1.3.6.1.4.1.1714.1.1.9',  # Logical volume
    '1.3.6.1.4.1.1714.1.1.11', # LUN mapping
]

for oid in volume_oids:
    print(f"\nTrying OID {oid}...")
    results = handler.walk(oid, max_time=10)
    if results and 'No Such Object' not in str(results):
        print(f"  Found {len(results)} entries")
        for o, v in results[:3]:
            print(f"    {o} = {v}")
    else:
        print(f"  No data")

print("\n" + "=" * 70)
