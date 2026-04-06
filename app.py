import os

os.environ["CRYPTOGRAPHY_OPENSSL_NO_LEGACY"] = "1"

from datetime import datetime as dt
import json

from arcgis.gis import GIS
from arcgis.features import FeatureLayerCollection

# ─────────────────────────────────────────────
# Configuration — update these before running
# ─────────────────────────────────────────────
AGOL_URL = "https://www.arcgis.com"  # or your org URL
USERNAME = "your_username"
PASSWORD = "your_password"

MANIFEST_PATH = r"C:\path\to\your\backups\manifest.json"
BACKUP_ROOT = r"C:\path\to\your\backups"


# Item IDs to skip
SKIP_IDS = [
    # "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",  # Layer name here
    # "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",  # Layer name here
]

# ============================================
# CONNECT TO AGOL
# ============================================
try:
    agol = GIS(AGOL_URL, USERNAME, PASSWORD, verify_cert=False)
    print("Logged into ArcGIS Online successfully")
except Exception as e:
    raise Exception("Failed to connect to AGOL") from e

# ============================================
# LOAD CONTENT
# ============================================
org_content = agol.content.search(
    query="", item_type="Feature Layer", max_items=1000, outside_org=False
)

# ============================================
# LOAD MANIFEST
# ============================================
if os.path.exists(manifest_path):
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
else:
    manifest = {}

# ============================================
# FUNCTION: GET LATEST EDIT DATE
# ============================================
def get_last_edit_date(fl):
    """Return the MOST RECENT lastEditDate across all layers/tables."""
    try:
        flc = FeatureLayerCollection(fl.url, agol)
        dates = []

        for layer in flc.layers + flc.tables:
            editing_info = layer.properties.get("editingInfo")
            if editing_info:
                last_edit = editing_info.get("lastEditDate")
                if last_edit:
                    dates.append(last_edit)

        return max(dates) if dates else None

    except Exception:
        return None

# ============================================
# MAIN LOOP
# ============================================
for fl in org_content:
    try:
        # Skip excluded items
        if fl.id in skip_ids:
            print(f"Skipping excluded item: {fl.title}")
            continue

        # Get last edit date
        last_edit_date = get_last_edit_date(fl)

        if last_edit_date is None:
            print(f"Could not retrieve editingInfo for: {fl.title} — skipping")
            continue

        last_edit_readable = dt.fromtimestamp(last_edit_date / 1000.0)
        last_known_edit = manifest.get(fl.id, {}).get("last_edit_date")

        # DEBUG (keep for now, remove later if desired)
        print(f"\nDEBUG → {fl.title}")
        print(f"  Current edit: {last_edit_date}")
        print(f"  Manifest edit: {last_known_edit}")

        # ============================================
        # CORE LOGIC (FIXED)
        # ============================================
        if last_known_edit and last_edit_date <= last_known_edit:
            print(f"No changes detected for: {fl.title} — skipping")
            continue

        # ============================================
        # BACKUP PROCESS
        # ============================================
        print(f"Backing up: {fl.title} (last modified {last_edit_readable})")

        today = dt.now().strftime("%Y-%m-%d")
        dated_folder = os.path.join(backup_root, today)
        os.makedirs(dated_folder, exist_ok=True)

        exported = fl.export(fl.title, "File Geodatabase")
        exported.download(save_path=dated_folder)
        exported.delete()

        # ============================================
        # UPDATE MANIFEST (SAFE WRITE)
        # ============================================
        manifest[fl.id] = {
            "title": fl.title,
            "last_backup": today,
            "last_edit_date": last_edit_date,
        }

        # Write atomically (prevents corruption if script crashes)
        temp_manifest = manifest_path + ".tmp"
        with open(temp_manifest, "w") as f:
            json.dump(manifest, f, indent=2)

        os.replace(temp_manifest, manifest_path)

        print(f"Backup complete: {fl.title} → {dated_folder}")

    except Exception as e:
        print(f"Failed to download {fl.title}")
        print(f"Error: {e}")
