from utils.snmp_handler import SNMPHandler

handler = SNMPHandler('192.168.2.116', 'public')

# Test get
print("Testing SNMP get...")
sys_desc = handler.get('1.3.6.1.2.1.1.1.0')
print(f"System Description: {sys_desc}")

sys_name = handler.get('1.3.6.1.2.1.1.5.0')
print(f"System Name: {sys_name}")

# Test walk
print("\nTesting SNMP walk (first 10 results)...")
results = handler.walk('1.3.6.1.4.1.1714')
for i, (oid, value) in enumerate(results[:10]):
    print(f"  {oid} = {value}")

print(f"\nTotal Infortrend OIDs found: {len(results)}")
