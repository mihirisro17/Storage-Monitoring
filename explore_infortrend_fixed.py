"""
utils/snmp_handler.py

Infortrend SNMP Handler
=======================
Handles all SNMP communication with Infortrend storage systems via
subprocess-based snmpwalk/snmpget/snmpbulkwalk commands.

Infortrend Enterprise OID Base: iso.3.6.1.4.1.1714.1.1
  .5  → Disk Table
  .6  → Volume Table
  .8  → RAID Table
  .9  → Logical Volume Table

Usage:
    from utils.snmp_handler import SNMPHandler
    handler = SNMPHandler("192.168.2.116", "public")
    disk_results = handler.walk("1.3.6.1.4.1.1714.1.1.5", max_time=20)
    disk_data = SNMPHandler.parse_table(disk_results, "DISK")
"""

import subprocess
import logging
from typing import Optional, Dict, Any, List, Tuple

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Infortrend OID Constants
# ─────────────────────────────────────────────────────────────────────────────

INFORTREND_BASE_OID = "1.3.6.1.4.1.1714.1.1"

OID_SYSTEM = {
    "sys_desc": "1.3.6.1.2.1.1.1.0",
    "sys_uptime": "1.3.6.1.2.1.1.3.0",
    "sys_contact": "1.3.6.1.2.1.1.4.0",
    "sys_name": "1.3.6.1.2.1.1.5.0",
    "sys_location": "1.3.6.1.2.1.1.6.0",
}

OID_TABLES = {
    "disk": f"{INFORTREND_BASE_OID}.5",
    "volume": f"{INFORTREND_BASE_OID}.6",
    "raid": f"{INFORTREND_BASE_OID}.8",
    "logical_volume": f"{INFORTREND_BASE_OID}.9",
}

# Column index maps per table (based on Infortrend SNMP MIB structure)
DISK_COLUMNS = {
    "1": "disk_id",
    "2": "channel",
    "3": "target_id",
    "4": "lun",
    "5": "model",
    "6": "serial",
    "7": "firmware",
    "8": "capacity_mb",
    "9": "state",
    "10": "smart_status",
    "11": "temperature_c",
    "12": "type",
}

RAID_COLUMNS = {
    "1": "raid_id",
    "2": "name",
    "3": "level",
    "4": "state",
    "5": "capacity_mb",
    "6": "disk_count",
    "7": "spare_count",
    "8": "stripe_size",
    "9": "write_policy",
    "10": "read_policy",
}

VOLUME_COLUMNS = {
    "1": "volume_id",
    "2": "name",
    "3": "raid_id",
    "4": "state",
    "5": "capacity_mb",
    "6": "used_mb",
    "7": "free_mb",
    "8": "type",
}

LOGICAL_VOLUME_COLUMNS = {
    "1": "lv_id",
    "2": "name",
    "3": "volume_id",
    "4": "state",
    "5": "capacity_mb",
    "6": "host_lun",
    "7": "cache_mode",
    "8": "type",
    "9": "extra",
}


# ─────────────────────────────────────────────────────────────────────────────
# SNMP Handler Class
# ─────────────────────────────────────────────────────────────────────────────


class SNMPHandler:
    """
    Handle SNMP connections using system snmpwalk/snmpget commands.

    All methods return parsed results directly. No external Python SNMP
    library required — uses net-snmp CLI tools only.
    """

    def __init__(
        self,
        hostname: str,
        community: str = "public",
        port: int = 161,
        timeout: int = 5,
    ):
        self.hostname = hostname
        self.community = community
        self.port = port
        self.timeout = timeout
        self._target = f"{hostname}:{port}"

    # ─────────────────────────────────────────────────────────────────────────
    # Core SNMP Methods
    # ─────────────────────────────────────────────────────────────────────────

    def get(self, oid: str) -> Optional[str]:
        """
        Fetch a single OID value via snmpget.

        Returns:
            Parsed string value, or None on failure.
        """
        try:
            cmd = [
                "snmpget",
                "-v2c",
                "-c",
                self.community,
                "-t",
                str(self.timeout),
                self._target,
                oid,
            ]
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=self.timeout + 2
            )
            if result.returncode == 0:
                return self._parse_value(result.stdout.strip())
            logger.debug(f"SNMP get failed for {oid}: {result.stderr.strip()}")
            return None

        except subprocess.TimeoutExpired:
            logger.warning(f"SNMP get timed out for {oid}")
            return None
        except Exception as e:
            logger.error(f"SNMP get error for {oid}: {e}")
            return None

    def walk(self, oid: str, max_time: int = 60) -> List[Tuple[str, str]]:
        """
        Walk an OID subtree via snmpwalk.

        Args:
            oid:      Base OID to walk.
            max_time: Subprocess timeout in seconds (default 60).

        Returns:
            List of (oid_string, value) tuples.
        """
        results = []
        try:
            cmd = [
                "snmpwalk",
                "-v2c",
                "-c",
                self.community,
                "-t",
                str(self.timeout),
                "-r",
                "1",
                self._target,
                oid,
            ]
            logger.info(f"Walking OID {oid} on {self.hostname} ...")
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=max_time
            )
            if result.returncode == 0:
                results = self._parse_output(result.stdout)
                logger.info(f"Walk complete: {len(results)} entries from {oid}")
            else:
                logger.warning(f"snmpwalk error: {result.stderr[:200]}")

        except subprocess.TimeoutExpired:
            logger.warning(f"snmpwalk timed out after {max_time}s for {oid}")
        except Exception as e:
            logger.error(f"snmpwalk exception for {oid}: {e}")

        return results

    def bulk_walk(
        self, oid: str, max_repetitions: int = 50, max_time: int = 60
    ) -> List[Tuple[str, str]]:
        """
        Walk an OID subtree via snmpbulkwalk (faster for large tables).

        Args:
            oid:              Base OID to walk.
            max_repetitions:  Max-repetitions value for GETBULK (default 50).
            max_time:         Subprocess timeout in seconds (default 60).

        Returns:
            List of (oid_string, value) tuples.
        """
        results = []
        try:
            cmd = [
                "snmpbulkwalk",
                "-v2c",
                "-c",
                self.community,
                "-t",
                str(self.timeout),
                "-r",
                "1",
                "-Cn0",
                f"-Cr{max_repetitions}",
                self._target,
                oid,
            ]
            logger.info(f"Bulk walking OID {oid} ...")
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=max_time
            )
            if result.returncode == 0:
                results = self._parse_output(result.stdout)
                logger.info(f"Bulk walk complete: {len(results)} entries from {oid}")
            else:
                logger.warning(f"snmpbulkwalk error: {result.stderr[:200]}")

        except subprocess.TimeoutExpired:
            logger.warning(f"snmpbulkwalk timed out after {max_time}s for {oid}")
        except Exception as e:
            logger.error(f"snmpbulkwalk exception for {oid}: {e}")

        return results

    def get_multiple(self, oids: List[str]) -> Dict[str, str]:
        """
        Fetch multiple OID values sequentially via snmpget.

        Returns:
            Dict mapping oid → value for successful lookups.
        """
        results = {}
        for oid in oids:
            value = self.get(oid)
            if value is not None:
                results[oid] = value
        return results

    def test_connectivity(self) -> bool:
        """
        Ping device with a sysDescr get. Returns True if reachable.
        """
        val = self.get(OID_SYSTEM["sys_desc"])
        ok = val is not None
        logger.info(f"Connectivity to {self.hostname}: {'OK' if ok else 'FAILED'}")
        return ok

    # ─────────────────────────────────────────────────────────────────────────
    # High-Level Infortrend Helpers
    # ─────────────────────────────────────────────────────────────────────────

    def get_system_info(self) -> Dict[str, str]:
        """
        Fetch standard SNMP system MIB values.

        Returns:
            Dict with keys: sys_desc, sys_uptime, sys_contact, sys_name, sys_location.
        """
        info = {}
        for key, oid in OID_SYSTEM.items():
            val = self.get(oid)
            info[key] = val if val else "N/A"
        logger.info(f"System info for {self.hostname}: {info}")
        return info

    def get_disks(self, use_bulk: bool = True) -> Dict[str, Dict[str, str]]:
        """
        Fetch all disk entries from the Infortrend disk table (OID .5).

        Returns:
            Dict keyed by disk index, each entry containing named columns.
        """
        raw = (
            self.bulk_walk(OID_TABLES["disk"])
            if use_bulk
            else self.walk(OID_TABLES["disk"], max_time=30)
        )
        return self.parse_table(raw, "DISK", column_map=DISK_COLUMNS)

    def get_raid_sets(self, use_bulk: bool = True) -> Dict[str, Dict[str, str]]:
        """
        Fetch all RAID set entries from the Infortrend RAID table (OID .8).

        Returns:
            Dict keyed by RAID index, each entry containing named columns.
        """
        raw = (
            self.bulk_walk(OID_TABLES["raid"])
            if use_bulk
            else self.walk(OID_TABLES["raid"], max_time=15)
        )
        return self.parse_table(raw, "RAID", column_map=RAID_COLUMNS)

    def get_volumes(self, use_bulk: bool = True) -> Dict[str, Dict[str, str]]:
        """
        Fetch all volume entries from the Infortrend volume table (OID .6).

        Returns:
            Dict keyed by volume index, each entry containing named columns.
        """
        raw = (
            self.bulk_walk(OID_TABLES["volume"])
            if use_bulk
            else self.walk(OID_TABLES["volume"], max_time=20)
        )
        return self.parse_table(raw, "VOLUME", column_map=VOLUME_COLUMNS)

    def get_logical_volumes(self, use_bulk: bool = True) -> Dict[str, Dict[str, str]]:
        """
        Fetch all logical volume entries from the Infortrend LV table (OID .9).

        Returns:
            Dict keyed by LV index, each entry containing named columns.
        """
        raw = (
            self.bulk_walk(OID_TABLES["logical_volume"])
            if use_bulk
            else self.walk(OID_TABLES["logical_volume"], max_time=20)
        )
        return self.parse_table(
            raw, "LOGICAL_VOLUME", column_map=LOGICAL_VOLUME_COLUMNS
        )

    def get_all(self) -> Dict[str, Any]:
        """
        Fetch system info + all four tables in one call.

        Returns:
            Dict with keys: system_info, disks, raid_sets, volumes, logical_volumes.
        """
        logger.info(f"Fetching all SNMP data from {self.hostname} ...")
        return {
            "system_info": self.get_system_info(),
            "disks": self.get_disks(),
            "raid_sets": self.get_raid_sets(),
            "volumes": self.get_volumes(),
            "logical_volumes": self.get_logical_volumes(),
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Parsing Utilities (static — usable without an instance)
    # ─────────────────────────────────────────────────────────────────────────

    @staticmethod
    def parse_table(
        results: List[Tuple[str, str]],
        table_name: str,
        column_map: Optional[Dict[str, str]] = None,
        verbose: bool = True,
        preview_count: int = 100,
    ) -> Dict[str, Dict[str, str]]:
        """
        Parse raw SNMP walk results into a structured dict keyed by row index.

        OID format expected:
            iso.3.6.1.4.1.1714.1.1.<TABLE>.<ENTRY>..<COLUMN>.<INDEX>
            or numeric equivalent

        Args:
            results:       List of (oid_str, value) tuples from walk/bulk_walk.
            table_name:    Label for logging/printing.
            column_map:    Optional dict mapping column number → human-readable name.
            verbose:       If True, print summary and preview rows to stdout.
            preview_count: Number of rows to preview when verbose=True.

        Returns:
            Dict[index_str → Dict[column_name → value]]
        """
        data: Dict[str, Dict[str, str]] = {}

        for oid, value in results:
            # Normalize OID: strip iso. prefix and known base
            normalized = oid.replace("iso.", "1.").replace("1.3.6.1.4.1.1714.1.1.", "")
            parts = normalized.split(".")

            # Minimum structure: TABLE.ENTRY_ID.COLUMN.INDEX
            if len(parts) < 3:
                continue

            column_num = parts[-2]
            index = parts[-1]

            # Resolve column name
            if column_map and column_num in column_map:
                col_key = column_map[column_num]
            else:
                col_key = f"col_{column_num}"

            if index not in data:
                data[index] = {"_index": index}

            data[index][col_key] = value

        if verbose:
            print(f"\n{'─' * 60}")
            print(f"  {table_name} TABLE  |  {len(data)} entries")
            print(f"{'─' * 60}")

            sorted_keys = sorted(
                data.keys(), key=lambda x: int(x) if x.isdigit() else x
            )

            for idx in sorted_keys[:preview_count]:
                print(f"\n  [{table_name} #{idx}]")
                for key, val in sorted(data[idx].items()):
                    if key != "_index":
                        print(f"    {key:20s}: {val}")

            if len(data) > preview_count:
                print(f"\n  ... and {len(data) - preview_count} more entries.")

        return data

    @staticmethod
    def _parse_output(stdout: str) -> List[Tuple[str, str]]:
        """
        Parse raw snmpwalk/snmpbulkwalk stdout into (oid, value) tuples.
        Handles:  OID = TYPE: value
        """
        results = []
        for line in stdout.strip().splitlines():
            line = line.strip()
            if not line or "=" not in line:
                continue
            oid_part, _, value_part = line.partition("=")
            oid_str = oid_part.strip()
            value_str = value_part.strip()
            # Strip type prefix  e.g.  "STRING: foo"  → "foo"
            if ":" in value_str:
                value_str = value_str.split(":", 1)[1].strip()
            value_str = value_str.strip('"')
            results.append((oid_str, value_str))
        return results

    @staticmethod
    def _parse_value(raw_line: str) -> Optional[str]:
        """
        Extract value from a single snmpget output line.
        Format:  OID = TYPE: value
        """
        if "=" not in raw_line:
            return raw_line or None
        _, _, value_part = raw_line.partition("=")
        value_str = value_part.strip()
        if ":" in value_str:
            value_str = value_str.split(":", 1)[1].strip()
        return value_str.strip('"') or None

    # ─────────────────────────────────────────────────────────────────────────
    # Dunder helpers
    # ─────────────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return f"SNMPHandler(host={self.hostname}, community={self.community}, port={self.port})"


# ─────────────────────────────────────────────────────────────────────────────
# Standalone exploration / smoke-test  (python utils/snmp_handler.py)
# ─────────────────────────────────────────────────────────────────────────────


def _explore(host: str = "192.168.2.116", community: str = "public") -> None:
    """
    Full exploration of Infortrend SNMP structure.
    Run directly:  python utils/snmp_handler.py
    """
    handler = SNMPHandler(host, community)

    print("=" * 70)
    print("EXPLORING INFORTREND SNMP STRUCTURE")
    print(f"  Host      : {host}")
    print(f"  Community : {community}")
    print("=" * 70)

    # ── System Info ──────────────────────────────────────────────────────────
    print("\n[0] SYSTEM INFO")
    print("-" * 70)
    info = handler.get_system_info()
    for k, v in info.items():
        print(f"  {k:20s}: {v}")

    # ── Disk Table ───────────────────────────────────────────────────────────
    print("\n[1] DISK TABLE  (OID 1.3.6.1.4.1.1714.1.1.5)")
    print("-" * 70)
    disk_raw = handler.walk(OID_TABLES["disk"], max_time=20)
    print(f"  Raw entries : {len(disk_raw)}")
    disk_data = SNMPHandler.parse_table(disk_raw, "DISK", column_map=DISK_COLUMNS)

    # ── RAID Table ───────────────────────────────────────────────────────────
    print("\n[2] RAID TABLE  (OID 1.3.6.1.4.1.1714.1.1.8)")
    print("-" * 70)
    raid_raw = handler.walk(OID_TABLES["raid"], max_time=15)
    print(f"  Raw entries : {len(raid_raw)}")
    raid_data = SNMPHandler.parse_table(raid_raw, "RAID", column_map=RAID_COLUMNS)

    # ── Volume Table ─────────────────────────────────────────────────────────
    print("\n[3] VOLUME TABLE  (OID 1.3.6.1.4.1.1714.1.1.6)")
    print("-" * 70)
    volume_raw = handler.walk(OID_TABLES["volume"], max_time=20)
    print(f"  Raw entries : {len(volume_raw)}")
    volume_data = SNMPHandler.parse_table(
        volume_raw, "VOLUME", column_map=VOLUME_COLUMNS
    )

    # ── Logical Volume Table ─────────────────────────────────────────────────
    print("\n[4] LOGICAL VOLUME TABLE  (OID 1.3.6.1.4.1.1714.1.1.9)")
    print("-" * 70)
    lv_raw = handler.walk(OID_TABLES["logical_volume"], max_time=20)
    print(f"  Raw entries : {len(lv_raw)}")
    lv_data = SNMPHandler.parse_table(
        lv_raw, "LOGICAL_VOLUME", column_map=LOGICAL_VOLUME_COLUMNS
    )

    # ── Summary ──────────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"  Disks           : {len(disk_data)}")
    print(f"  RAID Sets       : {len(raid_data)}")
    print(f"  Volumes         : {len(volume_data)}")
    print(f"  Logical Volumes : {len(lv_data)}")
    print("=" * 70)


if __name__ == "__main__":
    import sys

    host = sys.argv[1] if len(sys.argv) > 1 else "192.168.2.116"
    community = sys.argv[2] if len(sys.argv) > 2 else "public"
    _explore(host, community)
