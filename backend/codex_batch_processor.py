"""
Automated Batch Processor for Codex:
1. Reads `backend/remaining_dishes_for_codex.json`.
2. Checks which target image files are present in `frontend/public/assets/food/`.
3. Updates `menu_items.image_url` strictly for those dishes.
4. Verifies updates and reports progress.
"""
import os
import json
import psycopg2

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(BASE_DIR, "backend", "remaining_dishes_for_codex.json")
ASSETS_DIR = os.path.join(BASE_DIR, "frontend", "public", "assets", "food")

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://postgres.bmehrpoplhzxoghhtfsi:3HmlreLb90w6zev9@aws-1-ap-northeast-1.pooler.supabase.com:6543/postgres?sslmode=require"
)

def run():
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        dishes = json.load(f)

    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()

    ready_to_update = []
    for d in dishes:
        img_file = os.path.join(ASSETS_DIR, d["target_filename"])
        if os.path.exists(img_file) and os.path.getsize(img_file) > 0:
            ready_to_update.append(d)

    print(f"Total remaining dishes in catalog: {len(dishes)}")
    print(f"Images detected in assets/food: {len(ready_to_update)}")

    if not ready_to_update:
        print("No new images detected in frontend/public/assets/food/ to process.")
        cur.close()
        conn.close()
        return

    updated_dishes = 0
    updated_records = 0

    for d in ready_to_update:
        name = d["name"]
        url = d["target_image_url"]

        # Only update image_url
        cur.execute(
            "UPDATE menu_items SET image_url = %s WHERE name = %s RETURNING id;",
            (url, name)
        )
        rows = cur.fetchall()
        count = len(rows)
        if count > 0:
            updated_dishes += 1
            updated_records += count
            print(f"[OK] Updated '{name}' ({count} records) -> {url}")
        else:
            print(f"[WARN] Dish '{name}' returned 0 rows to update.")

    conn.commit()
    cur.close()
    conn.close()

    print("\n==========================================")
    print(f"SUCCESS: {updated_dishes} dishes ({updated_records} records) updated in DB.")
    print("==========================================")

if __name__ == "__main__":
    run()
