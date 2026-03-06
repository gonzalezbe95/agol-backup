import os

os.environ["CRYPTOGRAPHY_OPENSSL_NO_LEGACY"] = "1"

from datetime import datetime as dt
import json

from arcgis.gis import GIS

# ─────────────────────────────────────────────
# Configuration — update these before running
# ─────────────────────────────────────────────
AGOL_URL = "https://www.arcgis.com"  # or your org URL
USERNAME = "your_username"
PASSWORD = "your_password"

MANIFEST_PATH = r"C:\path\to\your\backups\manifest.json"
BACKUP_ROOT = r"C:\path\to\your\backups"

# Item IDs of feature layers to skip (e.g. join views, unsupported layers)
SKIP_IDS = [
    # "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",  # Layer name here
    # "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",  # Layer name here
]
# ─────────────────────────────────────────────

try:
    agol = GIS(AGOL_URL, USERNAME, PASSWORD, verify_cert=False)
    print("Successfully logged into ArcGIS Online")
except Exception as e:
    print(f"Unable to login: {e}")

org_content = agol.content.search(
    query="", item_type="Feature Layer", max_items=1000, outside_org=False
)

# Load manifest once before the loop
if os.path.exists(MANIFEST_PATH):
    with open(MANIFEST_PATH, "r") as f:
        manifest = json.load(f)
else:
    manifest = {}

for fl in org_content:
    try:
        # Skip excluded item IDs
        if fl.id in SKIP_IDS:
            print(f"Skipping excluded item: {fl.title}")
            continue

        modified_timestamp_sec = fl.modified / 1000.0
        modified_date = dt.fromtimestamp(modified_timestamp_sec)

        last_modified = manifest.get(fl.id, {}).get("agol_modified")

        if fl.modified == last_modified:
            print(f"No changes detected for: {fl.title} — skipping")

        else:
            print(
                f"Feature Layer: {fl.title} was last modified on {modified_date}, backing up data in process..."
            )

            # Create timestamped folder
            today = dt.now().strftime("%Y-%m-%d")
            dated_folder = os.path.join(BACKUP_ROOT, today)
            os.makedirs(dated_folder, exist_ok=True)

            # Export and download zip
            exported = fl.export(fl.title, "File Geodatabase")
            exported.download(save_path=dated_folder)
            exported.delete()

            # Update manifest
            manifest[fl.id] = {
                "title": fl.title,
                "last_backup": today,
                "agol_modified": fl.modified,
            }

            with open(MANIFEST_PATH, "w") as f:
                json.dump(manifest, f, indent=2)

            print(f"Backup complete: {fl.title} → {dated_folder}")

    except Exception as e:
        print(f"Failed to download {fl.title}")
        print(f"Error: {e}")
