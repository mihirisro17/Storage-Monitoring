from utils.snmp_handler import SNMPHandler

handler = SNMPHandler('192.168.2.116', 'public')

print("=" * 60)
print("INFORTREND SNMP TEST")
print("=" * 60)

# Test basic info
print("\n1. System Information:")
sys_desc = handler.get('1.3.6.1.2.1.1.1.0')
sys_name = handler.get('1.3.6.1.2.1.1.5.0')
sys_uptime = handler.get('1.3.6.1.2.1.1.3.0')
print(f"   Description: {sys_desc}")
print(f"   Name: {sys_name}")
print(f"   Uptime: {sys_uptime}")

# Try specific Infortrend OID branches (not full tree)
print("\n2. Trying specific Infortrend OID branches...")

# Try common storage OIDs
test_oids = [
    ('1.3.6.1.4.1.1714.1.1.5', 'Disk Table'),
    ('1.3.6.1.4.1.1714.1.1.8', 'RAID Table'),
    ('1.3.6.1.4.1.1714.1.1.10', 'Volume Table'),
    ('1.3.6.1.4.1.1714.1.1.12', 'LUN Table'),
]

for oid, name in test_oids:
    print(f"\n   Testing {name} ({oid})...")
    results = handler.walk(oid, max_time=15)
    print(f"   Found {len(results)} entries")
    
    if results:
        print(f"   First 3 entries:")
        for i, (o, v) in enumerate(results[:3]):
            print(f"     {o} = {v}")

print("\n" + "=" * 60)
print("Test completed!")
