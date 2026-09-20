# HANDOFF TO CODEX: Jaya Dhaba Food Image Replacement Task

## 1. Mission Overview
The objective is to replace generic/placeholder images (`/chicken.png`, `/biryani.png`, `/paneer.png`, `/kofta.png`, `/haleem.png`, `/food1.jpg`, `/mutton.png`) across the Jaya Dhaba production database with dish-specific, high-quality food photography images stored in `frontend/public/assets/food/`.

---

## 2. Critical Safety Invariants — MUST READ FIRST
* **DO NOT** modify the database schema, table structures, constraints, or migrations.
* **DO NOT** modify any column other than `image_url` in table `menu_items`.
* **DO NOT** modify prices! (Specifically, `Chicken Biryani Handi` has `price = 0.00` by design in this DB; **preserve it exactly**).
* **DO NOT** modify dish names, categories, descriptions, or availability.
* **DO NOT** modify frontend React components, styling, or routing.
* **DO NOT** modify backend Render deployment configurations or environment variables.
* **DO NOT** commit or push to Git without explicit user confirmation.
* **DO NOT** touch the 3 pre-existing original images from Sep 13:
  1. `Chilli Chicken Biryani` -> `/assets/food/chilli_chicken_biryani_1789294886160.jpg`
  2. `Spl. Fry Piece Biryani` -> `/assets/food/fry_piece_biryani_1789294842812.jpg`
  3. `Spl.Chicken Biryani (boneless)` -> `/assets/food/spl_chicken_biryani_1789294859501.jpg`

---

## 3. Real Current State (Verified)

| Metric | Total | Completed | Remaining |
|---|:---:|:---:|:---:|
| **Total Database Records (`menu_items`)** | 180 | 30 | **150** |
| **Total Distinct Dishes** | 99 | 16 | **83** |
| **Dish-specific Images in `assets/food/`** | 99 | 16 | **83** |

### 16 Dishes Already Completed & Deployed:
1. `Chilli Chicken Biryani` (Pre-existing, 2 recs) -> `/assets/food/chilli_chicken_biryani_1789294886160.jpg`
2. `Spl. Fry Piece Biryani` (Pre-existing, 2 recs) -> `/assets/food/fry_piece_biryani_1789294842812.jpg`
3. `Spl.Chicken Biryani (boneless)` (Pre-existing, 2 recs) -> `/assets/food/spl_chicken_biryani_1789294859501.jpg`
4. `Cashew Nut Chicken` (2 recs) -> `/assets/food/cashew_nut_chicken.jpg`
5. `Chicken 555` (2 recs) -> `/assets/food/chicken_555.jpg`
6. `Chicken 65` (2 recs) -> `/assets/food/chicken_65.jpg`
7. `Chicken 65 Biryani` (2 recs) -> `/assets/food/chicken_65_biryani.jpg`
8. `Chicken Biryani Handi` (2 recs) -> `/assets/food/chicken_biryani_handi.jpg`
9. `Chicken Biryani Mini` (2 recs) -> `/assets/food/chicken_biryani_mini.jpg`
10. `Chicken Lollypop Biryani` (2 recs) -> `/assets/food/chicken_lollipop_biryani.jpg`
11. `Chicken Maggie` (1 rec) -> `/assets/food/chicken_maggie.jpg`
12. `Chicken Majestic` (2 recs) -> `/assets/food/chicken_majestic.jpg`
13. `Chicken Pakoda` (1 rec) -> `/assets/food/chicken_pakoda.jpg`
14. `Chicken. Fry` (2 recs) -> `/assets/food/chicken_fry.jpg`
15. `Chilli Baby Corn` (2 recs) -> `/assets/food/chilli_baby_corn.jpg`
16. `Chilli Chicken` (2 recs) -> `/assets/food/chilli_chicken.jpg`

---

## 4. Key Paths & Reference Files

* **Project Root**: `c:\Users\Rakesh\Jaya-dhaba\`
* **Food Images Destination**: `c:\Users\Rakesh\Jaya-dhaba\frontend\public\assets\food\`
* **Remaining Dishes JSON**: `c:\Users\Rakesh\Jaya-dhaba\backend\remaining_dishes_for_codex.json` (contains all 83 remaining dishes with record counts, target filenames, and tuned prompts)
* **Master Rollback SQL**: `c:\Users\Rakesh\Jaya-dhaba\backend\scratch_rollback_image_urls.sql` (180 SQL statements to restore initial image URLs if ever needed)
* **Menu Data Snapshot**: `c:\Users\Rakesh\Jaya-dhaba\backend\scratch_menu_items.json`

---

## 5. Codex Execution Workflow

For each batch (recommend batches of 10 dishes):

### Step 1: Generate or Acquire the Image
* Aspect ratio: `1:1` square.
* Style: Professional restaurant food photography, warm ambient lighting, shallow depth of field, appetizing authentic Indian/Indo-Chinese plating.
* Use the tuned prompts in `backend/remaining_dishes_for_codex.json`.

### Step 2: Save to Frontend Directory
* Save or copy image directly to: `frontend/public/assets/food/<target_filename>` (e.g., `frontend/public/assets/food/chilli_egg.jpg`).
* Confirm file exists and is non-empty.

### Step 3: Update Live Database `image_url`
Execute SQL update matching strictly by exact dish name:
```sql
UPDATE menu_items 
SET image_url = '/assets/food/<target_filename>'
WHERE name = '<exact_name>';
```
*Note: Some dish names have dots or special spacing (e.g., `Chicken. Fry`, `Chk. Noodles`, `Veg.Fried Rice`). Match by exact string as listed in `remaining_dishes_for_codex.json`.*

### Step 4: Verify Update
Run a verification query confirming:
```sql
SELECT name, image_url, COUNT(*) 
FROM menu_items 
WHERE name = '<exact_name>'
GROUP BY name, image_url;
```
Ensure row count matches expected record count and `image_url` starts with `/assets/food/`.

---

## 6. Complete List of 83 Remaining Dishes

| # | Exact DB Name | Records | Target Filename | Target `image_url` |
|:---:|---|:---:|---|---|
| 14 | Chilli Egg | 2 | `chilli_egg.jpg` | `/assets/food/chilli_egg.jpg` |
| 15 | Chilli Mushroom | 2 | `chilli_mushroom.jpg` | `/assets/food/chilli_mushroom.jpg` |
| 16 | Chilli Paneer | 2 | `chilli_paneer.jpg` | `/assets/food/chilli_paneer.jpg` |
| 17 | Chk. Clear Soup | 1 | `chicken_clear_soup.jpg` | `/assets/food/chicken_clear_soup.jpg` |
| 18 | Chk. Lemon Coriander Soup | 1 | `chicken_lemon_coriander_soup.jpg` | `/assets/food/chicken_lemon_coriander_soup.jpg` |
| 19 | Chk. Manchuria | 2 | `chicken_manchuria.jpg` | `/assets/food/chicken_manchuria.jpg` |
| 20 | Chk. Noodles | 2 | `chicken_noodles.jpg` | `/assets/food/chicken_noodles.jpg` |
| 21 | Chk. Sweet Corn Soup | 1 | `chicken_sweet_corn_soup.jpg` | `/assets/food/chicken_sweet_corn_soup.jpg` |
| 22 | Chk.Drumstick | 2 | `chicken_drumstick.jpg` | `/assets/food/chicken_drumstick.jpg` |
| 23 | Chk.Fried Rice | 2 | `chicken_fried_rice.jpg` | `/assets/food/chicken_fried_rice.jpg` |
| 24 | Chk.Hongkong Rice | 2 | `chk_hongkong_rice.jpg` | `/assets/food/chk_hongkong_rice.jpg` |
| 25 | Chk.hot n Sour Soup | 1 | `chicken_hot_sour_soup.jpg` | `/assets/food/chicken_hot_sour_soup.jpg` |
| 26 | Chk.Lolypop | 2 | `chicken_lollipop.jpg` | `/assets/food/chicken_lollipop.jpg` |
| 27 | Chk.Manchow Soup | 1 | `chicken_manchow_soup.jpg` | `/assets/food/chicken_manchow_soup.jpg` |
| 28 | Chk.Schezwan Noodles | 2 | `chicken_schezwan_noodles.jpg` | `/assets/food/chicken_schezwan_noodles.jpg` |
| 29 | Chk.Shanghai Roll | 2 | `chicken_shanghai_roll.jpg` | `/assets/food/chicken_shanghai_roll.jpg` |
| 30 | Chk.Singapore Noodles | 2 | `chicken_singapore_noodles.jpg` | `/assets/food/chicken_singapore_noodles.jpg` |
| 31 | Chk.Spring Roll | 2 | `chicken_spring_roll.jpg` | `/assets/food/chicken_spring_roll.jpg` |
| 32 | Corn Fried Rice | 2 | `corn_fried_rice.jpg` | `/assets/food/corn_fried_rice.jpg` |
| 33 | Crispy Chicken | 2 | `crispy_chicken.jpg` | `/assets/food/crispy_chicken.jpg` |
| 34 | Crispy Corn | 2 | `crispy_corn.jpg` | `/assets/food/crispy_corn.jpg` |
| 35 | Crispy Veg. | 2 | `crispy_veg.jpg` | `/assets/food/crispy_veg.jpg` |
| 36 | Dal Rice | 2 | `dal_rice.jpg` | `/assets/food/dal_rice.jpg` |
| 37 | Dragon Chicken | 2 | `dragon_chicken.jpg` | `/assets/food/dragon_chicken.jpg` |
| 38 | Egg 65 | 2 | `egg_65.jpg` | `/assets/food/egg_65.jpg` |
| 39 | Egg Biryani | 2 | `egg_biryani.jpg` | `/assets/food/egg_biryani.jpg` |
| 40 | Egg Fried Rice | 2 | `egg_fried_rice.jpg` | `/assets/food/egg_fried_rice.jpg` |
| 41 | Egg Maggie | 1 | `egg_maggie.jpg` | `/assets/food/egg_maggie.jpg` |
| 42 | Egg Manchuria | 2 | `egg_manchuria.jpg` | `/assets/food/egg_manchuria.jpg` |
| 43 | Egg. Noodles | 2 | `egg_noodles.jpg` | `/assets/food/egg_noodles.jpg` |
| 44 | Extra Chicken | 2 | `extra_chicken.jpg` | `/assets/food/extra_chicken.jpg` |
| 45 | Extra Egg | 2 | `extra_egg.jpg` | `/assets/food/extra_egg.jpg` |
| 46 | Finger Chicken | 2 | `finger_chicken.jpg` | `/assets/food/finger_chicken.jpg` |
| 47 | Fish Biryani | 2 | `fish_biryani.jpg` | `/assets/food/fish_biryani.jpg` |
| 48 | Fish Fried Rice | 2 | `fish_fried_rice.jpg` | `/assets/food/fish_fried_rice.jpg` |
| 49 | French Fries | 1 | `french_fries.jpg` | `/assets/food/french_fries.jpg` |
| 50 | Gobi 65 | 2 | `gobi_65.jpg` | `/assets/food/gobi_65.jpg` |
| 51 | Gobi Fried Rice | 2 | `gobi_fried_rice.jpg` | `/assets/food/gobi_fried_rice.jpg` |
| 52 | Gongura Chicken Biryani | 2 | `gongura_chicken_biryani.jpg` | `/assets/food/gongura_chicken_biryani.jpg` |
| 53 | Gongura Mutton Biryani | 2 | `gongura_mutton_biryani.jpg` | `/assets/food/gongura_mutton_biryani.jpg` |
| 54 | Hot Garlic Veg. | 2 | `hot_garlic_veg.jpg` | `/assets/food/hot_garlic_veg.jpg` |
| 55 | Jeera Rice | 2 | `jeera_rice.jpg` | `/assets/food/jeera_rice.jpg` |
| 56 | Kaju Biryani | 2 | `kaju_biryani.jpg` | `/assets/food/kaju_biryani.jpg` |
| 57 | Kaju Paneer Biryani | 2 | `kaju_paneer_biryani.jpg` | `/assets/food/kaju_paneer_biryani.jpg` |
| 58 | Lemon Rice | 2 | `lemon_rice.jpg` | `/assets/food/lemon_rice.jpg` |
| 59 | Manchuria Fried Rice | 2 | `manchuria_fried_rice.jpg` | `/assets/food/manchuria_fried_rice.jpg` |
| 60 | Masala Maggie | 1 | `masala_maggie.jpg` | `/assets/food/masala_maggie.jpg` |
| 61 | Mix Non-Veg Fried Rice | 2 | `mix_non_veg_fried_rice.jpg` | `/assets/food/mix_non_veg_fried_rice.jpg` |
| 62 | Mixed Non-Veg Noodles | 2 | `mixed_non_veg_noodles.jpg` | `/assets/food/mixed_non_veg_noodles.jpg` |
| 63 | Mushroom 65 | 2 | `mushroom_65.jpg` | `/assets/food/mushroom_65.jpg` |
| 64 | Mushroom Biryani | 2 | `mushroom_biryani.jpg` | `/assets/food/mushroom_biryani.jpg` |
| 65 | Mushroom Fried Rice | 2 | `mushroom_fried_rice.jpg` | `/assets/food/mushroom_fried_rice.jpg` |
| 66 | Mutton Biryani | 2 | `mutton_biryani.jpg` | `/assets/food/mutton_biryani.jpg` |
| 67 | Paneer Biryani | 2 | `paneer_biryani.jpg` | `/assets/food/paneer_biryani.jpg` |
| 68 | Paneer Fried Rice | 2 | `paneer_fried_rice.jpg` | `/assets/food/paneer_fried_rice.jpg` |
| 69 | Paneer Majestic | 2 | `paneer_majestic.jpg` | `/assets/food/paneer_majestic.jpg` |
| 70 | Paneer Manchurian | 2 | `paneer_manchurian.jpg` | `/assets/food/paneer_manchurian.jpg` |
| 71 | Paneer Pakoda | 1 | `paneer_pakoda.jpg` | `/assets/food/paneer_pakoda.jpg` |
| 72 | Pepper Chicken | 2 | `pepper_chicken.jpg` | `/assets/food/pepper_chicken.jpg` |
| 73 | Plain Maggie | 1 | `plain_maggie.jpg` | `/assets/food/plain_maggie.jpg` |
| 74 | Plain Rice | 2 | `plain_rice.jpg` | `/assets/food/plain_rice.jpg` |
| 75 | Potato 65 | 2 | `potato_65.jpg` | `/assets/food/potato_65.jpg` |
| 76 | Prawn Fried Rice | 2 | `prawn_fried_rice.jpg` | `/assets/food/prawn_fried_rice.jpg` |
| 77 | Prawns Biryani | 2 | `prawns_biryani.jpg` | `/assets/food/prawns_biryani.jpg` |
| 78 | Schezwan Fried Rice | 2 | `schezwan_fried_rice.jpg` | `/assets/food/schezwan_fried_rice.jpg` |
| 79 | Seseme Chicken | 2 | `sesame_chicken.jpg` | `/assets/food/sesame_chicken.jpg` |
| 80 | Shanghai Roll | 2 | `shanghai_roll.jpg` | `/assets/food/shanghai_roll.jpg` |
| 81 | Tomato Rice | 2 | `tomato_rice.jpg` | `/assets/food/tomato_rice.jpg` |
| 82 | Veg Biryani | 2 | `veg_biryani.jpg` | `/assets/food/veg_biryani.jpg` |
| 83 | Veg. Clear Soup | 1 | `veg_clear_soup.jpg` | `/assets/food/veg_clear_soup.jpg` |
| 84 | Veg. Lemon Coriander Soup | 1 | `veg_lemon_coriander_soup.jpg` | `/assets/food/veg_lemon_coriander_soup.jpg` |
| 85 | Veg. Manchuria | 2 | `veg_manchuria.jpg` | `/assets/food/veg_manchuria.jpg` |
| 86 | Veg. Manchurian Noodles | 2 | `veg_manchurian_noodles.jpg` | `/assets/food/veg_manchurian_noodles.jpg` |
| 87 | Veg. Noodles | 2 | `veg_noodles.jpg` | `/assets/food/veg_noodles.jpg` |
| 88 | Veg. Pakoda | 1 | `veg_pakoda.jpg` | `/assets/food/veg_pakoda.jpg` |
| 89 | Veg. Singapore Noodles | 2 | `veg_singapore_noodles.jpg` | `/assets/food/veg_singapore_noodles.jpg` |
| 90 | Veg. Sweet Corn Soup | 1 | `veg_sweet_corn_soup.jpg` | `/assets/food/veg_sweet_corn_soup.jpg` |
| 91 | Veg.Fried Rice | 2 | `veg_fried_rice.jpg` | `/assets/food/veg_fried_rice.jpg` |
| 92 | Veg.Hot n Sour Soup | 1 | `veg_hot_sour_soup.jpg` | `/assets/food/veg_hot_sour_soup.jpg` |
| 93 | Veg.Manchow Soup | 1 | `veg_manchow_soup.jpg` | `/assets/food/veg_manchow_soup.jpg` |
| 94 | Veg.Schezwan Fried Rice | 2 | `veg_schezwan_fried_rice.jpg` | `/assets/food/veg_schezwan_fried_rice.jpg` |
| 95 | Veg.Schezwan Noodles | 2 | `veg_schezwan_noodles.jpg` | `/assets/food/veg_schezwan_noodles.jpg` |
| 96 | Veg.Spring Roll | 2 | `veg_spring_roll.jpg` | `/assets/food/veg_spring_roll.jpg` |

---

## 7. Emergency Rollback Procedure
If any issue occurs, run:
```bash
python backend/scratch_rollback_image_urls.sql  # Or execute the SQL file directly via psql
```
This restores all 180 `image_url` fields back to their original state prior to this work.
