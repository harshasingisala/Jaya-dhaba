import json
import psycopg2
from services.portion_pricing import resolve_unit_price, portion_options_for_name, PAPER_MENU_PORTIONS

DATABASE_URL = "postgresql://postgres.bmehrpoplhzxoghhtfsi:3HmlreLb90w6zev9@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres"

# Target specs from prompt
EXPECTED_MENU = [
    # 🍚 FRIED RICE – VEG
    ("Veg. Fried Rice", "Fried Rice Veg", 80, 150),
    ("Veg. Schezwan Fried Rice", "Fried Rice Veg", 90, 170),
    ("Manchuria Fried Rice", "Fried Rice Veg", 120, 220),
    ("Paneer Fried Rice", "Fried Rice Veg", 149, 299),
    ("Mushroom Fried Rice", "Fried Rice Veg", 149, 299),
    ("Corn Fried Rice", "Fried Rice Veg", 130, 250),
    ("Gobi Fried Rice", "Fried Rice Veg", 130, 250),
    ("Tomato Rice", "Fried Rice Veg", 110, None),
    ("Jeera Rice", "Fried Rice Veg", 110, None),
    ("Lemon Rice", "Fried Rice Veg", 110, None),
    ("Plain Rice", "Fried Rice Veg", 50, None),

    # 🍗 FRIED RICE – NON VEG
    ("Egg Fried Rice", "Fried Rice Non Veg", 80, 150),
    ("Chicken.Fried Rice", "Fried Rice Non Veg", 90, 170),
    ("Chicken Schezwan Frd Rice", "Fried Rice Non Veg", 100, 180),
    ("Fish Fried Rice", "Fried Rice Non Veg", 149, 280),
    ("Prawn Fried Rice", "Fried Rice Non Veg", 190, 340),
    ("Mix Non-Veg Fried Rice", "Fried Rice Non Veg", 180, 340),
    ("Chicken. Hongkong Rice", "Fried Rice Non Veg", 140, 250),
    ("Extra Egg", "Fried Rice Non Veg", 20, None),
    ("Extra Chicken", "Fried Rice Non Veg", 50, None),

    # 🍜 NOODLES VEG
    ("Veg. Noodles", "Noodles Veg", 80, 150),
    ("Veg. Schezwan Noodles", "Noodles Veg", 90, 170),
    ("Veg. Manchurian Noodles", "Noodles Veg", 130, 250),
    ("Veg. Singapore Noodles", "Noodles Veg", 120, 220),

    # 🍜 NOODLES NON VEG
    ("Egg. Noodles", "Noodles Non Veg", 90, 170),
    ("Chk. Noodles", "Noodles Non Veg", 100, 180),
    ("Chk.Schezwan Noodles", "Noodles Non Veg", 120, 220),
    ("Mixed Non-Veg Noodles", "Noodles Non Veg", 180, 350),
    ("Chk.Singapore Noodles", "Noodles Non Veg", 120, 220),

    # 🍨 ICE CREAMS
    ("Vanilla", "Ice Creams", 30, 60),
    ("Butterscotch", "Ice Creams", 30, 60),
    ("Chocolate", "Ice Creams", 30, 60),
    ("Mango", "Ice Creams", 30, 60),
    ("Gulab Jamun", "Ice Creams", 20, 40),

    # 🍽️ CATERING SERVICES
    ("Paneer butter masala (2 phulka Free)", "Veg Curries", 299, None),
    ("Butter chicken (2 phulka Free)", "Non Veg Curries", 449, None),

    # 🍗 SPECIAL
    ("Telangana Chicken", "Non Veg Curries", 399, None),

    # 🍛 CURRIES
    ("Mixed Veg. Curry", "Veg Curries", 130, 250),
    ("Kadai Veg.", "Veg Curries", 140, 250),
    ("Veg. Kheema Masala", "Veg Curries", 140, 250),
    ("Veg.Kolhapuri", "Veg Curries", 140, 250),
    ("Baby Corn Masala", "Veg Curries", 189, 260),
    ("Kadai Paneer", "Veg Curries", 199, 299),
    ("Paneer Butter Masala", "Veg Curries", 199, 299),
    ("Punjabi Paneer", "Veg Curries", 199, 299),
    ("Paneer Hyderabadi", "Veg Curries", 199, 299),
    ("Mushroom Masala", "Veg Curries", 199, 299),
    ("Mushroom Chatpat", "Veg Curries", 199, 320),
    ("Kaju Panner", "Veg Curries", 229, 349),
    ("Veg Corn Chatpat", "Veg Curries", 180, None),
    ("Dal Fry", "Dal", 90, 160),
    ("Dal Tadka", "Dal", 100, 180),
    ("Tomato Dal", "Dal", 120, 220),
    ("Butter Dal", "Dal", 150, 299),

    # 🍗 NON VEG CURRIES
    ("Chicken curry", "Non Veg Curries", 150, 250),
    ("Chicken Masala", "Non Veg Curries", 180, 320),
    ("Chicken Hyderabad", "Non Veg Curries", 220, 350),
    ("Afghani Chicken", "Non Veg Curries", 220, 349),
    ("Chk.Rogan Josh", "Non Veg Curries", 220, 349),
    ("Chicken Chatpat", "Non Veg Curries", 249, 450),
    ("Butter Chicken (Boneless)", "Non Veg Curries", 240, 450),
    ("Chicken Moghlai", "Non Veg Curries", 240, 399),
    ("JD Spl.Chicken", "Non Veg Curries", 220, 399),
    ("Kadai chicken", "Non Veg Curries", 220, 349),
    ("Mutton Masala", "Mutton Curries", 260, 499),
    ("Mutton Curry", "Mutton Curries", 260, 499),
    ("Mutton Fry", "Mutton Curries", None, 399),
    ("Kadai Mutton", "Mutton Curries", None, 499),

    # 🥚 EGG
    ("Boiled Egg", "Egg", 20, None),
    ("Omlet", "Egg", 60, None),
    ("Egg Burgi", "Egg", 80, 150),
    ("Egg Curry", "Egg", 120, 220),
    ("Egg Masala", "Egg", 140, 250),
    ("Egg Kheema Masala", "Egg", 180, 330),

    # 🫓 ROTI / PARATHA
    ("Phulka", "Roti", 15, None),
    ("Chapati", "Roti", 20, None),
    ("Tawa Roti", "Roti", 20, None),
    ("Butter Roti", "Roti", 30, None),
    ("Ghee Roti", "Roti", 35, None),
    ("Paneer Parata", "Roti", 80, None),
    ("Plain Parota(Wheat)", "Roti", 35, None),

    # 🐟 SEA FOOD
    ("Fish Fry", "Sea Food", 70, None),
    ("Fish Curry", "Sea Food", 140, 250),
    ("Fish Masala", "Sea Food", 170, 320),
    ("Apollo Fish", "Sea Food", 280, 399),
    ("Chilli Fish", "Sea Food", 280, 399),
    ("Fish 65", "Sea Food", 280, 399),
    ("Finger Fish", "Sea Food", 399, None),
    ("Chilli Prawns", "Sea Food", 260, 480),
    ("Loose Prawns", "Sea Food", 299, None),
    ("Prawns 65", "Sea Food", 299, None),
    ("Prawns Curry", "Sea Food", 270, 480),
]

class FakeItem:
    def __init__(self, name, price):
        self.name = name
        self.price = price

def run_tests():
    print("=== TESTING PORTION PRICING RESOLUTION ===")
    errors = []
    
    for name, cat, p1, p2 in EXPECTED_MENU:
        # Check PAPER_MENU_PORTIONS
        opts = portion_options_for_name(name)
        if not opts:
            errors.append(f"Missing in PAPER_MENU_PORTIONS: {name}")
            continue
            
        if p1 is not None and p2 is not None:
            if opts.get("single") != p1:
                errors.append(f"{name} single price mismatch: expected {p1}, got {opts.get('single')}")
            if opts.get("full") != p2:
                errors.append(f"{name} full price mismatch: expected {p2}, got {opts.get('full')}")
                
            # Test resolve_unit_price
            item = FakeItem(name, p2)
            single_resolved = resolve_unit_price(item, "Portion: Single")
            full_resolved = resolve_unit_price(item, "Portion: Full")
            if single_resolved != p1:
                errors.append(f"{name} resolve_unit_price single failed: {single_resolved} != {p1}")
            if full_resolved != p2:
                errors.append(f"{name} resolve_unit_price full failed: {full_resolved} != {p2}")
        else:
            expected_single = p1 if p1 is not None else p2
            resolved = resolve_unit_price(FakeItem(name, expected_single), "")
            if resolved != expected_single:
                errors.append(f"{name} single price resolution failed: {resolved} != {expected_single}")
                
    if errors:
        print(f"FAILED with {len(errors)} errors:")
        for e in errors[:10]:
            print(f"  - {e}")
        return False
    else:
        print(f"All {len(EXPECTED_MENU)} items correctly resolved in portion_pricing service!")
        
    print("\n=== TESTING POSTGRESQL DATABASE ===")
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()
    
    cur.execute("""
        SELECT i.name, c.name, i.price, i.description
        FROM menu_items i
        JOIN menu_categories c ON c.id = i.category_id
        WHERE i.deleted_at IS NULL;
    """)
    db_items = {r[0]: (r[1], r[2], r[3]) for r in cur.fetchall()}
    
    db_errors = []
    for name, cat, p1, p2 in EXPECTED_MENU:
        if name not in db_items:
            db_errors.append(f"Item '{name}' not found in active DB menu_items!")
            continue
            
        db_cat, db_price, db_desc = db_items[name]
        if db_cat != cat:
            db_errors.append(f"Category mismatch for '{name}': expected '{cat}', got '{db_cat}'")
            
        expected_price = p2 if p2 is not None else p1
        if db_price != expected_price:
            db_errors.append(f"Price mismatch for '{name}': expected {expected_price}, got {db_price}")
            
        if p1 is not None and p2 is not None:
            expected_desc = f"Half ₹{p1} / Full ₹{p2}"
            if db_desc != expected_desc:
                db_errors.append(f"Description mismatch for '{name}': expected '{expected_desc}', got '{db_desc}'")
                
    cur.close()
    conn.close()
    
    if db_errors:
        print(f"FAILED DB verification with {len(db_errors)} errors:")
        for e in db_errors[:10]:
            print(f"  - {e}")
        return False
    else:
        print(f"All {len(EXPECTED_MENU)} items verified in PostgreSQL database!")
        return True

if __name__ == "__main__":
    success = run_tests()
    if not success:
        exit(1)
