from utils.snmp_handler import SNMPHandler

handler = SNMPHandler('192.168.2.116', 'public')

print("=" * 70)
print("EXPLORING INFORTREND SNMP STRUCTURE (FIXED)")
print("=" * 70)

def parse_table(results, table_name):
    """Parse SNMP table results into structured data"""
    data = {}
    for oid, value in results:
        # Parse OID - format: iso.3.6.1.4.1.1714.1.1.TABLE.1.COLUMN.INDEX
        parts = oid.replace('iso.', '').replace('1.3.6.1.4.1.1714.1.1.', '').split('.')
        
        if len(parts) >= 3:
            # parts = [TABLE, 1, COLUMN, INDEX]
            column = parts[-2] if len(parts) > 2 else 'unknown'
            index = parts[-1]
            
            if index not in data:
                data[index] = {'_index': index}
            data[index][f'col_{column}'] = value
    
    print(f"\n{table_name}:")
    print(f"Total entries: {len(data)}")
    
    # Show first 3
    for idx in sorted(data.keys(), key=lambda x: int(x) if x.isdigit() else 0)[:3]:
        print(f"\n  {table_name} #{idx}:")
        for key, val in sorted(data[idx].items()):
            if key != '_index':
                print(f"    {key}: {val}")
    
    return data

# Disk Table
print("\n1. DISK TABLE (OID 1.3.6.1.4.1.1714.1.1.5)")
print("-" * 70)
disk_results = handler.walk('1.3.6.1.4.1.1714.1.1.5', max_time=20)
print(f"Raw results: {len(disk_results)} entries")
disk_data = parse_table(disk_results, "DISK")

# RAID Table
print("\n" + "=" * 70)
print("2. RAID TABLE (OID 1.3.6.1.4.1.1714.1.1.8)")
print("-" * 70)
raid_results = handler.walk('1.3.6.1.4.1.1714.1.1.8', max_time=15)
print(f"Raw results: {len(raid_results)} entries")
raid_data = parse_table(raid_results, "RAID")

# Volume Table (found at OID 6)
print("\n" + "=" * 70)
print("3. VOLUME TABLE (OID 1.3.6.1.4.1.1714.1.1.6)")
print("-" * 70)
volume_results = handler.walk('1.3.6.1.4.1.1714.1.1.6', max_time=20)
print(f"Raw results: {len(volume_results)} entries")
volume_data = parse_table(volume_results, "VOLUME")

# Logical Volume Table (OID 9)
print("\n" + "=" * 70)
print("4. LOGICAL VOLUME TABLE (OID 1.3.6.1.4.1.1714.1.1.9)")
print("-" * 70)
lv_results = handler.walk('1.3.6.1.4.1.1714.1.1.9', max_time=20)
print(f"Raw results: {len(lv_results)} entries")
lv_data = parse_table(lv_results, "LOGICAL VOLUME")

print("\n" + "=" * 70)
print("SUMMARY:")
print(f"  Disks: {len(disk_data)}")
print(f"  RAID sets: {len(raid_data)}")
print(f"  Volumes: {len(volume_data)}")
print(f"  Logical Volumes: {len(lv_data)}")
print("=" * 70)
