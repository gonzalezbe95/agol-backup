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

try:
    agol = GIS(AGOL_URL, USERNAME, PASSWORD, verify_cert=False)
    print("Logging into Puyallup Tribe GIS - Service ArcGIS Online Account")
except Exception as e:
    print("Unable to login. Invalid username or password")

org_content = agol.content.search(
    query="", item_type="Feature Layer", max_items=1000, outside_org=False
)

# Load manifest once before the loop
if os.path.exists(manifest_path):
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
else:
    manifest = {}


def get_last_edit_date(fl):
    """Get lastEditDate from layer or table level editingInfo."""
    try:
        flc = FeatureLayerCollection(fl.url, agol)
        for layer in flc.layers + flc.tables:
            editing_info = layer.properties.get("editingInfo")
            if editing_info:
                last_edit = editing_info.get("lastEditDate")
                if last_edit:
                    return last_edit
    except Exception:
        pass
    return None


for fl in org_content:
    try:
        # Skip excluded item IDs
        if fl.id in skip_ids:
            print(f"Skipping excluded item: {fl.title}")
            continue

        # Get lastEditDate from feature service
        last_edit_date = get_last_edit_date(fl)

        if last_edit_date is None:
            print(f"Could not retrieve editingInfo for: {fl.title} — skipping")
            continue

        last_edit_readable = dt.fromtimestamp(last_edit_date / 1000.0)
        last_known_edit = manifest.get(fl.id, {}).get("last_edit_date")

        if last_edit_date == last_known_edit:
            print(f"No changes detected for: {fl.title} — skipping")

        else:
            print(
                f"Feature Layer: {fl.title} was last modified on {last_edit_readable}, backing up data in process..."
            )

            # Create timestamped folder
            today = dt.now().strftime("%Y-%m-%d")
            dated_folder = os.path.join(backup_root, today)
            os.makedirs(dated_folder, exist_ok=True)

            # Export and download zip
            exported = fl.export(fl.title, "File Geodatabase")
            exported.download(save_path=dated_folder)
            exported.delete()

            # Update manifest
            manifest[fl.id] = {
                "title": fl.title,
                "last_backup": today,
                "last_edit_date": last_edit_date,
            }

            with open(manifest_path, "w") as f:
                json.dump(manifest, f, indent=2)

            print(f"Backup complete: {fl.title} → {dated_folder}")

    except Exception as e:
        print(f"Failed to download {fl.title}")
        print(f"Error: {e}")
