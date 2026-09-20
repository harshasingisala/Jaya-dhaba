from __future__ import annotations

import re


PAPER_MENU_PORTIONS: dict[str, dict[str, int]] = {
    "afghani chicken": {"single": 220, "full": 349},
    "aloo mutter": {"single": 159, "full": 230},
    "andhra chicken": {"full": 250, "single": 250},
    "apollo fish": {"single": 280, "full": 399},
    "baby corn masala": {"single": 189, "full": 260},
    "boiled egg": {"single": 20, "full": 20},
    "butter chicken": {"single": 240, "full": 450},
    "butter chicken (2 phulka free)": {"single": 449, "full": 449},
    "butter chicken (boneless)": {"single": 240, "full": 450},
    "butter chicken 2 phulka free": {"single": 449, "full": 449},
    "butter chicken(boneless)": {"single": 240, "full": 450},
    "butter dal": {"single": 150, "full": 299},
    "butter roti": {"single": 30, "full": 30},
    "butterscotch": {"single": 30, "full": 60},
    "butterscotch ice cream": {"single": 30, "full": 60},
    "chapati": {"single": 20, "full": 20},
    "chicken 65 biryani": {"single": 249, "full": 449},
    "chicken biryani handi": {"single": 180, "full": 180},
    "chicken biryani mini": {"single": 140, "full": 140},
    "chicken chatpat": {"single": 249, "full": 450},
    "chicken curry": {"single": 150, "full": 250},
    "chicken fried rice": {"single": 90, "full": 170},
    "chicken hongkong rice": {"single": 140, "full": 250},
    "chicken hyderabad": {"single": 220, "full": 350},
    "chicken hyderabadi": {"single": 220, "full": 350},
    "chicken lollypop biryani": {"single": 210, "full": 399},
    "chicken masala": {"single": 180, "full": 320},
    "chicken moghlai": {"single": 240, "full": 399},
    "chicken mughlai": {"single": 240, "full": 399},
    "chicken noodles": {"single": 100, "full": 180},
    "chicken rogan josh": {"single": 220, "full": 349},
    "chicken schezwan frd rice": {"single": 100, "full": 180},
    "chicken schezwan fried rice": {"single": 100, "full": 180},
    "chicken schezwan noodles": {"single": 120, "full": 220},
    "chicken singapore noodles": {"single": 120, "full": 220},
    "chicken. hongkong rice": {"single": 140, "full": 250},
    "chicken.fried rice": {"single": 90, "full": 170},
    "chilli chicken biryani": {"single": 249, "full": 449},
    "chilli fish": {"single": 280, "full": 399},
    "chilli prawns": {"single": 260, "full": 480},
    "chk family pack": {"family": 549},
    "chk fried rice": {"single": 90, "full": 170},
    "chk hongkong rice": {"single": 140, "full": 250},
    "chk masala": {"single": 180, "full": 320},
    "chk noodles": {"single": 100, "full": 180},
    "chk rogan josh": {"single": 220, "full": 349},
    "chk schezwan noodles": {"single": 120, "full": 220},
    "chk singapore noodles": {"single": 120, "full": 220},
    "chk. jumbo pack": {"jumbo": 799},
    "chk. masala": {"single": 180, "full": 320},
    "chk. noodles": {"single": 100, "full": 180},
    "chk.fried rice": {"single": 90, "full": 170},
    "chk.hongkong rice": {"single": 140, "full": 250},
    "chk.rogan josh": {"single": 220, "full": 349},
    "chk.schezwan noodles": {"single": 120, "full": 220},
    "chk.singapore noodles": {"single": 120, "full": 220},
    "chocolate": {"single": 30, "full": 60},
    "chocolate ice cream": {"single": 30, "full": 60},
    "coriander chicken": {"single": 189, "full": 349},
    "coriander mutton": {"single": 249, "full": 449},
    "coriander paneer": {"single": 179, "full": 299},
    "corn fried rice": {"single": 130, "full": 250},
    "corn masala": {"single": 159, "full": 249},
    "dal fry": {"single": 90, "full": 160},
    "dal tadka": {"single": 100, "full": 180},
    "egg bhurji": {"single": 80, "full": 150},
    "egg biryani": {"single": 110, "full": 210},
    "egg burgi": {"single": 80, "full": 150},
    "egg curry": {"single": 120, "full": 220},
    "egg fried rice": {"single": 80, "full": 150},
    "egg kheema masala": {"single": 180, "full": 330},
    "egg masala": {"single": 140, "full": 250},
    "egg noodles": {"single": 90, "full": 170},
    "egg. noodles": {"single": 90, "full": 170},
    "extra chicken": {"single": 50, "full": 50},
    "extra egg": {"single": 20, "full": 20},
    "finger fish": {"single": 399, "full": 399},
    "fish 65": {"single": 280, "full": 399},
    "fish biryani": {"single": 239, "full": 399},
    "fish curry": {"single": 140, "full": 250},
    "fish fried rice": {"single": 149, "full": 280},
    "fish fry": {"single": 70, "full": 70},
    "fish masala": {"single": 170, "full": 320},
    "ghee roti": {"single": 35, "full": 35},
    "gobi fried rice": {"single": 130, "full": 250},
    "gongura chicken": {"full": 280, "single": 280},
    "gongura chicken biryani": {"single": 249, "full": 449},
    "gongura mutton": {"full": 480, "single": 480},
    "gongura mutton biryani": {"single": 249, "full": 449},
    "gongura paneer": {"single": 179, "full": 299},
    "gulab jamun": {"single": 20, "full": 40},
    "jd spl chicken": {"single": 220, "full": 399},
    "jd spl.chicken": {"single": 220, "full": 399},
    "jeera rice": {"single": 110, "full": 110},
    "kadai chicken": {"single": 220, "full": 349},
    "kadai dal": {"single": 100, "full": 190},
    "kadai egg": {"single": 140, "full": 260},
    "kadai mutton": {"single": 499, "full": 499},
    "kadai paneer": {"single": 199, "full": 299},
    "kadai panner": {"single": 199, "full": 299},
    "kadai veg": {"single": 140, "full": 250},
    "kadai veg.": {"single": 140, "full": 250},
    "kaju biryani": {"single": 199, "full": 380},
    "kaju paneer": {"single": 229, "full": 349},
    "kaju paneer biryani": {"single": 249, "full": 399},
    "kaju panner": {"single": 229, "full": 349},
    "lemon rice": {"single": 110, "full": 110},
    "loose prawns": {"single": 299, "full": 299},
    "manchuria fried rice": {"single": 120, "full": 220},
    "mango": {"single": 30, "full": 60},
    "mango ice cream": {"single": 30, "full": 60},
    "mint chicken": {"single": 189, "full": 349},
    "mix non veg fried rice": {"single": 180, "full": 340},
    "mix non-veg fried rice": {"single": 180, "full": 340},
    "mix non-veg noodles": {"single": 180, "full": 350},
    "mixed non veg noodles": {"single": 180, "full": 350},
    "mixed non-veg fried rice": {"single": 180, "full": 340},
    "mixed non-veg noodles": {"single": 180, "full": 350},
    "mixed veg curry": {"single": 130, "full": 250},
    "mixed veg. curry": {"single": 130, "full": 250},
    "mushroom biryani": {"single": 179, "full": 339},
    "mushroom chatpat": {"single": 199, "full": 320},
    "mushroom fried rice": {"single": 149, "full": 299},
    "mushroom masala": {"single": 199, "full": 299},
    "mutter paneer": {"single": 169, "full": 249},
    "mutton biryani": {"single": 249, "full": 449},
    "mutton curry": {"single": 260, "full": 499},
    "mutton family pack": {"family": 899},
    "mutton fry": {"single": 399, "full": 399},
    "mutton jumbo pack": {"jumbo": 1399},
    "mutton masala": {"single": 260, "full": 499},
    "omelet": {"single": 60, "full": 60},
    "omelette": {"single": 60, "full": 60},
    "omlet": {"single": 60, "full": 60},
    "palak paneer": {"single": 179, "full": 249},
    "paneer biryani": {"single": 149, "full": 280},
    "paneer butter masala": {"single": 199, "full": 299},
    "paneer butter masala (2 phulka free)": {"single": 299, "full": 299},
    "paneer butter masala 2 phulka free": {"single": 299, "full": 299},
    "paneer fried rice": {"single": 149, "full": 299},
    "paneer hyderabadi": {"single": 199, "full": 299},
    "paneer kulchan": {"single": 179, "full": 249},
    "paneer parata": {"single": 80, "full": 80},
    "paneer paratha": {"single": 80, "full": 80},
    "panner butter masala": {"single": 199, "full": 299},
    "panner butter masala (2 phulka free)": {"single": 299, "full": 299},
    "panner fried rice": {"single": 149, "full": 299},
    "panner hyderabadi": {"single": 199, "full": 299},
    "panner parata": {"single": 80, "full": 80},
    "phulka": {"single": 15, "full": 15},
    "plain paratha": {"single": 35, "full": 35},
    "plain parota": {"single": 35, "full": 35},
    "plain parota (wheat)": {"single": 35, "full": 35},
    "plain parota(wheat)": {"single": 35, "full": 35},
    "plain rice": {"single": 50, "full": 50},
    "prawn 65": {"single": 299, "full": 299},
    "prawn curry": {"single": 270, "full": 480},
    "prawn fried rice": {"single": 190, "full": 340},
    "prawns 65": {"single": 299, "full": 299},
    "prawns biryani": {"single": 279, "full": 449},
    "prawns curry": {"single": 270, "full": 480},
    "punjabi paneer": {"single": 199, "full": 299},
    "punjabi panner": {"single": 199, "full": 299},
    "schezwan fried rice": {"single": 100, "full": 180},
    "spl. fry piece biryani": {"single": 249, "full": 449},
    "spl.chicken biryani (boneless)": {"single": 249, "full": 449},
    "tawa roti": {"single": 20, "full": 20},
    "telangana chicken": {"single": 399, "full": 399},
    "tomato dal": {"single": 120, "full": 220},
    "tomato rice": {"single": 110, "full": 110},
    "vanilla": {"single": 30, "full": 60},
    "vanilla ice cream": {"single": 30, "full": 60},
    "veg biryani": {"single": 120, "full": 220},
    "veg corn chatpat": {"single": 180, "full": 180},
    "veg fried rice": {"single": 80, "full": 150},
    "veg kheema masala": {"single": 140, "full": 250},
    "veg kolhapuri": {"single": 140, "full": 250},
    "veg manchurian noodles": {"single": 130, "full": 250},
    "veg noodles": {"single": 80, "full": 150},
    "veg schezwan fried rice": {"single": 90, "full": 170},
    "veg schezwan noodles": {"single": 90, "full": 170},
    "veg singapore noodles": {"single": 120, "full": 220},
    "veg. fried rice": {"single": 80, "full": 150},
    "veg. kheema masala": {"single": 140, "full": 250},
    "veg. manchurian noodles": {"single": 130, "full": 250},
    "veg. noodles": {"single": 80, "full": 150},
    "veg. schezwan fried rice": {"single": 90, "full": 170},
    "veg. schezwan noodles": {"single": 90, "full": 170},
    "veg. singapore noodles": {"single": 120, "full": 220},
    "veg.fried rice": {"single": 80, "full": 150},
    "veg.kolhapuri": {"single": 140, "full": 250},
    "veg.schezwan fried rice": {"single": 90, "full": 170},
    "veg.schezwan noodles": {"single": 90, "full": 170},
}

def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", str(name or "").strip().lower())


def extract_portion(note: str) -> str | None:
    raw = normalize_name(note)
    if raw in {"single", "mini", "half"}:
        return "single"
    if raw in {"full", "regular"}:
        return "full"
    if raw in {"family", "family pack"}:
        return "family"
    if raw in {"jumbo", "jumbo pack"}:
        return "jumbo"
    if raw == "handi":
        return "single"

    match = re.search(r"portion:\s*([a-zA-Z ]+)", str(note or ""), flags=re.IGNORECASE)
    if not match:
        return None
    value = normalize_name(match.group(1))
    if value in {"single", "mini", "half"}:
        return "single"
    if value in {"full", "regular"}:
        return "full"
    if value in {"family", "family pack"}:
        return "family"
    if value in {"jumbo", "jumbo pack"}:
        return "jumbo"
    if value == "handi":
        return "single"
    return value or None


def extract_note_price(note: str) -> int | None:
    match = re.search(r"portion:\s*[a-zA-Z ]+\s*\((\d+)\)", str(note or ""), flags=re.IGNORECASE)
    if not match:
        return None
    price = int(match.group(1))
    return price if price > 0 else None


def portion_options_for_name(name: str) -> dict[str, int]:
    return PAPER_MENU_PORTIONS.get(normalize_name(name), {})


def resolve_unit_price(menu_item, special_note: str = "") -> int:
    note_price = extract_note_price(special_note)
    if note_price:
        return note_price

    portion = extract_portion(special_note)

    # 1. Check relational portions attached to the MenuItem model instance
    portions = getattr(menu_item, "portions", None)
    if portions:
        if portion:
            for p in portions:
                if getattr(p, "active", True) and str(getattr(p, "name", "")).lower() == portion.lower():
                    return int(p.price)
        for p in portions:
            if getattr(p, "active", True) and getattr(p, "is_default", False):
                return int(p.price)
        for p in portions:
            if getattr(p, "active", True):
                return int(p.price)

    # 2. Fallback to PAPER_MENU_PORTIONS dictionary
    options = portion_options_for_name(getattr(menu_item, "name", ""))
    if portion and portion in options:
        return int(options[portion])
    if "full" in options:
        return int(options["full"])
    if "single" in options:
        return int(options["single"])
    return int(getattr(menu_item, "price", 0) or 0)
