import uuid
import psycopg2

DATABASE_URL = "postgresql://postgres.bmehrpoplhzxoghhtfsi:3HmlreLb90w6zev9@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres"

# Target menu specifications
MENU_ITEMS = [
    # 🍚 FRIED RICE – VEG
    {
        "name": "Veg. Fried Rice",
        "category": "Fried Rice Veg",
        "price1": 80,
        "price2": 150,
        "tags": ["vegetarian"],
        "image": "/assets/food/veg_manchuria.jpg",
        "match_names": ["Veg. Fried Rice", "Veg.Fried Rice", "Veg Fried Rice"]
    },
    {
        "name": "Veg. Schezwan Fried Rice",
        "category": "Fried Rice Veg",
        "price1": 90,
        "price2": 170,
        "tags": ["vegetarian", "spicy"],
        "image": "/assets/food/schezwan_fried_rice.jpg",
        "match_names": ["Veg. Schezwan Fried Rice", "Veg.Schezwan Fried Rice", "Veg Schezwan Fried Rice"]
    },
    {
        "name": "Manchuria Fried Rice",
        "category": "Fried Rice Veg",
        "price1": 120,
        "price2": 220,
        "tags": ["vegetarian"],
        "image": "/assets/food/manchuria_fried_rice.jpg",
        "match_names": ["Manchuria Fried Rice"]
    },
    {
        "name": "Paneer Fried Rice",
        "category": "Fried Rice Veg",
        "price1": 149,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/assets/food/paneer_fried_rice.jpg",
        "match_names": ["Paneer Fried Rice", "Panner Fried Rice"]
    },
    {
        "name": "Mushroom Fried Rice",
        "category": "Fried Rice Veg",
        "price1": 149,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/assets/food/mushroom_fried_rice.jpg",
        "match_names": ["Mushroom Fried Rice"]
    },
    {
        "name": "Corn Fried Rice",
        "category": "Fried Rice Veg",
        "price1": 130,
        "price2": 250,
        "tags": ["vegetarian"],
        "image": "/assets/food/corn_fried_rice.jpg",
        "match_names": ["Corn Fried Rice"]
    },
    {
        "name": "Gobi Fried Rice",
        "category": "Fried Rice Veg",
        "price1": 130,
        "price2": 250,
        "tags": ["vegetarian"],
        "image": "/assets/food/gobi_fried_rice.jpg",
        "match_names": ["Gobi Fried Rice"]
    },
    {
        "name": "Tomato Rice",
        "category": "Fried Rice Veg",
        "price1": 110,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/assets/food/tomato_rice.jpg",
        "match_names": ["Tomato Rice"]
    },
    {
        "name": "Jeera Rice",
        "category": "Fried Rice Veg",
        "price1": 110,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/assets/food/jeera_rice.jpg",
        "match_names": ["Jeera Rice"]
    },
    {
        "name": "Lemon Rice",
        "category": "Fried Rice Veg",
        "price1": 110,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/assets/food/lemon_rice.jpg",
        "match_names": ["Lemon Rice"]
    },
    {
        "name": "Plain Rice",
        "category": "Fried Rice Veg",
        "price1": 50,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/assets/food/plain_rice.jpg",
        "match_names": ["Plain Rice"]
    },

    # 🍗 FRIED RICE – NON VEG
    {
        "name": "Egg Fried Rice",
        "category": "Fried Rice Non Veg",
        "price1": 80,
        "price2": 150,
        "tags": ["egg"],
        "image": "/assets/food/egg_fried_rice.jpg",
        "match_names": ["Egg Fried Rice"]
    },
    {
        "name": "Chicken.Fried Rice",
        "category": "Fried Rice Non Veg",
        "price1": 90,
        "price2": 170,
        "tags": ["non-veg"],
        "image": "/assets/food/chicken_fried_rice.jpg",
        "match_names": ["Chicken.Fried Rice", "Chk.Fried Rice", "Chicken Fried Rice"]
    },
    {
        "name": "Chicken Schezwan Frd Rice",
        "category": "Fried Rice Non Veg",
        "price1": 100,
        "price2": 180,
        "tags": ["non-veg", "spicy"],
        "image": "/assets/food/schezwan_fried_rice.jpg",
        "match_names": ["Chicken Schezwan Frd Rice", "Schezwan Fried Rice"]
    },
    {
        "name": "Fish Fried Rice",
        "category": "Fried Rice Non Veg",
        "price1": 149,
        "price2": 280,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Fish Fried Rice"]
    },
    {
        "name": "Prawn Fried Rice",
        "category": "Fried Rice Non Veg",
        "price1": 190,
        "price2": 340,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/prawn_fried_rice.jpg",
        "match_names": ["Prawn Fried Rice"]
    },
    {
        "name": "Mix Non-Veg Fried Rice",
        "category": "Fried Rice Non Veg",
        "price1": 180,
        "price2": 340,
        "tags": ["non-veg"],
        "image": "/assets/food/mix_non_veg_fried_rice.jpg",
        "match_names": ["Mix Non-Veg Fried Rice", "Mixed Non-Veg Fried Rice"]
    },
    {
        "name": "Chicken. Hongkong Rice",
        "category": "Fried Rice Non Veg",
        "price1": 140,
        "price2": 250,
        "tags": ["non-veg"],
        "image": "/assets/food/chk_hongkong_rice.jpg",
        "match_names": ["Chicken. Hongkong Rice", "Chk.Hongkong Rice", "Chicken Hongkong Rice"]
    },
    {
        "name": "Extra Egg",
        "category": "Fried Rice Non Veg",
        "price1": 20,
        "price2": None,
        "tags": ["egg"],
        "image": "/assets/food/extra_egg.jpg",
        "match_names": ["Extra Egg"]
    },
    {
        "name": "Extra Chicken",
        "category": "Fried Rice Non Veg",
        "price1": 50,
        "price2": None,
        "tags": ["non-veg"],
        "image": "/assets/food/extra_chicken.jpg",
        "match_names": ["Extra Chicken"]
    },

    # 🍜 NOODLES VEG
    {
        "name": "Veg. Noodles",
        "category": "Noodles Veg",
        "price1": 80,
        "price2": 150,
        "tags": ["vegetarian"],
        "image": "/assets/food/chicken_noodles.jpg",
        "match_names": ["Veg. Noodles", "Veg Noodles"]
    },
    {
        "name": "Veg. Schezwan Noodles",
        "category": "Noodles Veg",
        "price1": 90,
        "price2": 170,
        "tags": ["vegetarian", "spicy"],
        "image": "/assets/food/chicken_schezwan_noodles.jpg",
        "match_names": ["Veg. Schezwan Noodles", "Veg.Schezwan Noodles", "Veg Schezwan Noodles"]
    },
    {
        "name": "Veg. Manchurian Noodles",
        "category": "Noodles Veg",
        "price1": 130,
        "price2": 250,
        "tags": ["vegetarian"],
        "image": "/assets/food/veg_manchurian_noodles.jpg",
        "match_names": ["Veg. Manchurian Noodles", "Veg Manchurian Noodles"]
    },
    {
        "name": "Veg. Singapore Noodles",
        "category": "Noodles Veg",
        "price1": 120,
        "price2": 220,
        "tags": ["vegetarian"],
        "image": "/assets/food/chicken_singapore_noodles.jpg",
        "match_names": ["Veg. Singapore Noodles", "Veg Singapore Noodles"]
    },

    # 🍜 NOODLES NON VEG
    {
        "name": "Egg. Noodles",
        "category": "Noodles Non Veg",
        "price1": 90,
        "price2": 170,
        "tags": ["egg"],
        "image": "/assets/food/egg_noodles.jpg",
        "match_names": ["Egg. Noodles", "Egg Noodles"]
    },
    {
        "name": "Chk. Noodles",
        "category": "Noodles Non Veg",
        "price1": 100,
        "price2": 180,
        "tags": ["non-veg"],
        "image": "/assets/food/chicken_noodles.jpg",
        "match_names": ["Chk. Noodles", "Chicken Noodles"]
    },
    {
        "name": "Chk.Schezwan Noodles",
        "category": "Noodles Non Veg",
        "price1": 120,
        "price2": 220,
        "tags": ["non-veg", "spicy"],
        "image": "/assets/food/chicken_schezwan_noodles.jpg",
        "match_names": ["Chk.Schezwan Noodles", "Chicken Schezwan Noodles"]
    },
    {
        "name": "Mixed Non-Veg Noodles",
        "category": "Noodles Non Veg",
        "price1": 180,
        "price2": 350,
        "tags": ["non-veg"],
        "image": "/assets/food/mixed_non_veg_noodles.jpg",
        "match_names": ["Mixed Non-Veg Noodles", "Mix Non-Veg Noodles"]
    },
    {
        "name": "Chk.Singapore Noodles",
        "category": "Noodles Non Veg",
        "price1": 120,
        "price2": 220,
        "tags": ["non-veg"],
        "image": "/assets/food/chicken_singapore_noodles.jpg",
        "match_names": ["Chk.Singapore Noodles", "Chicken Singapore Noodles"]
    },

    # 🍨 ICE CREAMS
    {
        "name": "Vanilla",
        "category": "Ice Creams",
        "price1": 30,
        "price2": 60,
        "tags": ["vegetarian", "dessert"],
        "image": "/kheer.png",
        "match_names": ["Vanilla", "Vanilla Ice Cream"]
    },
    {
        "name": "Butterscotch",
        "category": "Ice Creams",
        "price1": 30,
        "price2": 60,
        "tags": ["vegetarian", "dessert"],
        "image": "/kheer.png",
        "match_names": ["Butterscotch", "Butterscotch Ice Cream"]
    },
    {
        "name": "Chocolate",
        "category": "Ice Creams",
        "price1": 30,
        "price2": 60,
        "tags": ["vegetarian", "dessert"],
        "image": "/kheer.png",
        "match_names": ["Chocolate", "Chocolate Ice Cream"]
    },
    {
        "name": "Mango",
        "category": "Ice Creams",
        "price1": 30,
        "price2": 60,
        "tags": ["vegetarian", "dessert"],
        "image": "/kheer.png",
        "match_names": ["Mango", "Mango Ice Cream"]
    },
    {
        "name": "Gulab Jamun",
        "category": "Ice Creams",
        "price1": 20,
        "price2": 40,
        "tags": ["vegetarian", "dessert"],
        "image": "/double.png",
        "match_names": ["Gulab Jamun"]
    },

    # 🍽️ CATERING SERVICES FOR ALL OCCASIONS
    {
        "name": "Paneer butter masala (2 phulka Free)",
        "category": "Veg Curries",
        "price1": 299,
        "price2": None,
        "tags": ["vegetarian", "special"],
        "image": "/paneer.png",
        "match_names": ["Paneer butter masala (2 phulka Free)", "Paneer Butter Masala (2 Phulka Free)"]
    },
    {
        "name": "Butter chicken (2 phulka Free)",
        "category": "Non Veg Curries",
        "price1": 449,
        "price2": None,
        "tags": ["non-veg", "special"],
        "image": "/chicken.png",
        "match_names": ["Butter chicken (2 phulka Free)", "Butter Chicken (2 Phulka Free)"]
    },

    # 🍗 SPECIAL
    {
        "name": "Telangana Chicken",
        "category": "Non Veg Curries",
        "price1": 399,
        "price2": None,
        "tags": ["non-veg", "special", "spicy"],
        "image": "/assets/food/chicken_fry.jpg",
        "match_names": ["Telangana Chicken"]
    },

    # 🍛 CURRIES (VEG & DAL)
    {
        "name": "Mixed Veg. Curry",
        "category": "Veg Curries",
        "price1": 130,
        "price2": 250,
        "tags": ["vegetarian"],
        "image": "/kofta.png",
        "match_names": ["Mixed Veg. Curry", "Mixed Veg Curry"]
    },
    {
        "name": "Kadai Veg.",
        "category": "Veg Curries",
        "price1": 140,
        "price2": 250,
        "tags": ["vegetarian"],
        "image": "/kofta.png",
        "match_names": ["Kadai Veg.", "Kadai Veg"]
    },
    {
        "name": "Veg. Kheema Masala",
        "category": "Veg Curries",
        "price1": 140,
        "price2": 250,
        "tags": ["vegetarian"],
        "image": "/kofta.png",
        "match_names": ["Veg. Kheema Masala", "Veg Kheema Masala"]
    },
    {
        "name": "Veg.Kolhapuri",
        "category": "Veg Curries",
        "price1": 140,
        "price2": 250,
        "tags": ["vegetarian", "spicy"],
        "image": "/kofta.png",
        "match_names": ["Veg.Kolhapuri", "Veg Kolhapuri"]
    },
    {
        "name": "Baby Corn Masala",
        "category": "Veg Curries",
        "price1": 189,
        "price2": 260,
        "tags": ["vegetarian"],
        "image": "/assets/food/chilli_baby_corn.jpg",
        "match_names": ["Baby Corn Masala"]
    },
    {
        "name": "Kadai Paneer",
        "category": "Veg Curries",
        "price1": 199,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/paneer.png",
        "match_names": ["Kadai Paneer", "Kadai Panner"]
    },
    {
        "name": "Paneer Butter Masala",
        "category": "Veg Curries",
        "price1": 199,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/paneer.png",
        "match_names": ["Paneer Butter Masala", "Panner Butter Masala"]
    },
    {
        "name": "Punjabi Paneer",
        "category": "Veg Curries",
        "price1": 199,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/paneer.png",
        "match_names": ["Punjabi Paneer", "Punjabi Panner"]
    },
    {
        "name": "Paneer Hyderabadi",
        "category": "Veg Curries",
        "price1": 199,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/paneer.png",
        "match_names": ["Paneer Hyderabadi", "Panner Hyderabadi"]
    },
    {
        "name": "Mushroom Masala",
        "category": "Veg Curries",
        "price1": 199,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/assets/food/chilli_mushroom.jpg",
        "match_names": ["Mushroom Masala"]
    },
    {
        "name": "Mushroom Chatpat",
        "category": "Veg Curries",
        "price1": 199,
        "price2": 320,
        "tags": ["vegetarian", "spicy"],
        "image": "/assets/food/chilli_mushroom.jpg",
        "match_names": ["Mushroom Chatpat"]
    },
    {
        "name": "Kaju Panner",
        "category": "Veg Curries",
        "price1": 229,
        "price2": 349,
        "tags": ["vegetarian"],
        "image": "/paneer.png",
        "match_names": ["Kaju Panner", "Kaju Paneer"]
    },
    {
        "name": "Veg Corn Chatpat",
        "category": "Veg Curries",
        "price1": 180,
        "price2": None,
        "tags": ["vegetarian", "spicy"],
        "image": "/assets/food/crispy_corn.jpg",
        "match_names": ["Veg Corn Chatpat"]
    },
    {
        "name": "Dal Fry",
        "category": "Dal",
        "price1": 90,
        "price2": 160,
        "tags": ["vegetarian"],
        "image": "/kofta.png",
        "match_names": ["Dal Fry"]
    },
    {
        "name": "Dal Tadka",
        "category": "Dal",
        "price1": 100,
        "price2": 180,
        "tags": ["vegetarian"],
        "image": "/kofta.png",
        "match_names": ["Dal Tadka"]
    },
    {
        "name": "Tomato Dal",
        "category": "Dal",
        "price1": 120,
        "price2": 220,
        "tags": ["vegetarian"],
        "image": "/kofta.png",
        "match_names": ["Tomato Dal"]
    },
    {
        "name": "Butter Dal",
        "category": "Dal",
        "price1": 150,
        "price2": 299,
        "tags": ["vegetarian"],
        "image": "/kofta.png",
        "match_names": ["Butter Dal"]
    },

    # 🍗 NON VEG CURRIES
    {
        "name": "Chicken curry",
        "category": "Non Veg Curries",
        "price1": 150,
        "price2": 250,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Chicken curry", "Chicken Curry"]
    },
    {
        "name": "Chicken Masala",
        "category": "Non Veg Curries",
        "price1": 180,
        "price2": 320,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Chicken Masala", "Chk. Masala"]
    },
    {
        "name": "Chicken Hyderabad",
        "category": "Non Veg Curries",
        "price1": 220,
        "price2": 350,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Chicken Hyderabad", "Chicken Hyderabadi"]
    },
    {
        "name": "Afghani Chicken",
        "category": "Non Veg Curries",
        "price1": 220,
        "price2": 349,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Afghani Chicken"]
    },
    {
        "name": "Chk.Rogan Josh",
        "category": "Non Veg Curries",
        "price1": 220,
        "price2": 349,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Chk.Rogan Josh", "Chicken Rogan Josh"]
    },
    {
        "name": "Chicken Chatpat",
        "category": "Non Veg Curries",
        "price1": 249,
        "price2": 450,
        "tags": ["non-veg", "spicy"],
        "image": "/chicken.png",
        "match_names": ["Chicken Chatpat"]
    },
    {
        "name": "Butter Chicken (Boneless)",
        "category": "Non Veg Curries",
        "price1": 240,
        "price2": 450,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Butter Chicken (Boneless)", "Butter Chicken(Boneless)"]
    },
    {
        "name": "Chicken Moghlai",
        "category": "Non Veg Curries",
        "price1": 240,
        "price2": 399,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Chicken Moghlai", "Chicken Mughlai"]
    },
    {
        "name": "JD Spl.Chicken",
        "category": "Non Veg Curries",
        "price1": 220,
        "price2": 399,
        "tags": ["non-veg", "special"],
        "image": "/chicken.png",
        "match_names": ["JD Spl.Chicken", "JD Spl Chicken"]
    },
    {
        "name": "Kadai chicken",
        "category": "Non Veg Curries",
        "price1": 220,
        "price2": 349,
        "tags": ["non-veg"],
        "image": "/chicken.png",
        "match_names": ["Kadai chicken", "Kadai Chicken"]
    },
    {
        "name": "Mutton Masala",
        "category": "Mutton Curries",
        "price1": 260,
        "price2": 499,
        "tags": ["non-veg"],
        "image": "/mutton.png",
        "match_names": ["Mutton Masala"]
    },
    {
        "name": "Mutton Curry",
        "category": "Mutton Curries",
        "price1": 260,
        "price2": 499,
        "tags": ["non-veg"],
        "image": "/mutton.png",
        "match_names": ["Mutton Curry"]
    },
    {
        "name": "Mutton Fry",
        "category": "Mutton Curries",
        "price1": None,
        "price2": 399,
        "tags": ["non-veg"],
        "image": "/mutton.png",
        "match_names": ["Mutton Fry"]
    },
    {
        "name": "Kadai Mutton",
        "category": "Mutton Curries",
        "price1": None,
        "price2": 499,
        "tags": ["non-veg"],
        "image": "/mutton.png",
        "match_names": ["Kadai Mutton"]
    },

    # 🥚 EGG
    {
        "name": "Boiled Egg",
        "category": "Egg",
        "price1": 20,
        "price2": None,
        "tags": ["egg"],
        "image": "/assets/food/extra_egg.jpg",
        "match_names": ["Boiled Egg"]
    },
    {
        "name": "Omlet",
        "category": "Egg",
        "price1": 60,
        "price2": None,
        "tags": ["egg"],
        "image": "/assets/food/egg_fried_rice.jpg",
        "match_names": ["Omlet", "Omelet", "Omelette"]
    },
    {
        "name": "Egg Burgi",
        "category": "Egg",
        "price1": 80,
        "price2": 150,
        "tags": ["egg"],
        "image": "/assets/food/egg_fried_rice.jpg",
        "match_names": ["Egg Burgi", "Egg Bhurji"]
    },
    {
        "name": "Egg Curry",
        "category": "Egg",
        "price1": 120,
        "price2": 220,
        "tags": ["egg"],
        "image": "/assets/food/chilli_egg.jpg",
        "match_names": ["Egg Curry"]
    },
    {
        "name": "Egg Masala",
        "category": "Egg",
        "price1": 140,
        "price2": 250,
        "tags": ["egg"],
        "image": "/assets/food/egg_manchuria.jpg",
        "match_names": ["Egg Masala"]
    },
    {
        "name": "Egg Kheema Masala",
        "category": "Egg",
        "price1": 180,
        "price2": 330,
        "tags": ["egg"],
        "image": "/assets/food/egg_65.jpg",
        "match_names": ["Egg Kheema Masala"]
    },

    # 🫓 ROTI / PARATHA
    {
        "name": "Phulka",
        "category": "Roti",
        "price1": 15,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/naan.png",
        "match_names": ["Phulka"]
    },
    {
        "name": "Chapati",
        "category": "Roti",
        "price1": 20,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/naan.png",
        "match_names": ["Chapati"]
    },
    {
        "name": "Tawa Roti",
        "category": "Roti",
        "price1": 20,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/naan.png",
        "match_names": ["Tawa Roti"]
    },
    {
        "name": "Butter Roti",
        "category": "Roti",
        "price1": 30,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/naan.png",
        "match_names": ["Butter Roti"]
    },
    {
        "name": "Ghee Roti",
        "category": "Roti",
        "price1": 35,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/naan.png",
        "match_names": ["Ghee Roti"]
    },
    {
        "name": "Paneer Parata",
        "category": "Roti",
        "price1": 80,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/naan.png",
        "match_names": ["Paneer Parata", "Paneer Paratha", "Panner Parata"]
    },
    {
        "name": "Plain Parota(Wheat)",
        "category": "Roti",
        "price1": 35,
        "price2": None,
        "tags": ["vegetarian"],
        "image": "/naan.png",
        "match_names": ["Plain Parota(Wheat)", "Plain Parota (Wheat)", "Plain Parota", "Plain Paratha"]
    },

    # 🐟 SEA FOOD
    {
        "name": "Fish Fry",
        "category": "Sea Food",
        "price1": 70,
        "price2": None,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Fish Fry"]
    },
    {
        "name": "Fish Curry",
        "category": "Sea Food",
        "price1": 140,
        "price2": 250,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Fish Curry"]
    },
    {
        "name": "Fish Masala",
        "category": "Sea Food",
        "price1": 170,
        "price2": 320,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Fish Masala"]
    },
    {
        "name": "Apollo Fish",
        "category": "Sea Food",
        "price1": 280,
        "price2": 399,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Apollo Fish"]
    },
    {
        "name": "Chilli Fish",
        "category": "Sea Food",
        "price1": 280,
        "price2": 399,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Chilli Fish"]
    },
    {
        "name": "Fish 65",
        "category": "Sea Food",
        "price1": 280,
        "price2": 399,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Fish 65"]
    },
    {
        "name": "Finger Fish",
        "category": "Sea Food",
        "price1": 399,
        "price2": None,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/fish_fried_rice.jpg",
        "match_names": ["Finger Fish"]
    },
    {
        "name": "Chilli Prawns",
        "category": "Sea Food",
        "price1": 260,
        "price2": 480,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/prawn_fried_rice.jpg",
        "match_names": ["Chilli Prawns"]
    },
    {
        "name": "Loose Prawns",
        "category": "Sea Food",
        "price1": 299,
        "price2": None,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/prawn_fried_rice.jpg",
        "match_names": ["Loose Prawns"]
    },
    {
        "name": "Prawns 65",
        "category": "Sea Food",
        "price1": 299,
        "price2": None,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/prawn_fried_rice.jpg",
        "match_names": ["Prawns 65", "Prawn 65"]
    },
    {
        "name": "Prawns Curry",
        "category": "Sea Food",
        "price1": 270,
        "price2": 480,
        "tags": ["non-veg", "seafood"],
        "image": "/assets/food/prawn_fried_rice.jpg",
        "match_names": ["Prawns Curry", "Prawn Curry"]
    },
]


def apply_updates():
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()
    
    try:
        # 1. Fetch category IDs
        cur.execute("SELECT name, id FROM menu_categories WHERE active = true;")
        cat_map = {row[0]: str(row[1]) for row in cur.fetchall()}
        print(f"Loaded {len(cat_map)} active categories: {list(cat_map.keys())}")
        
        # 2. Fetch existing active items
        cur.execute("SELECT id, name, category_id FROM menu_items WHERE deleted_at IS NULL;")
        active_items = cur.fetchall()
        
        # Normalize helper
        def norm(s):
            return "".join(c for c in str(s).lower() if c.isalnum())
            
        active_map = {}
        for row in active_items:
            active_map[norm(row[1])] = row
            
        updated_count = 0
        inserted_count = 0
        
        import json
        
        for item in MENU_ITEMS:
            # Build description and effective price
            p1 = item["price1"]
            p2 = item["price2"]
            if p1 is not None and p2 is not None:
                desc = f"Half ₹{p1} / Full ₹{p2}"
                price = p2
            elif p2 is not None:
                desc = f"Price ₹{p2}"
                price = p2
            else:
                desc = f"Price ₹{p1}"
                price = p1
                
            cat_name = item["category"]
            cat_id = cat_map.get(cat_name)
            if not cat_id:
                raise Exception(f"Category '{cat_name}' not found in active categories!")
                
            # Check if active row exists by any of match_names
            found_row = None
            for mn in item["match_names"]:
                nmn = norm(mn)
                if nmn in active_map:
                    found_row = active_map[nmn]
                    break
                    
            if found_row:
                item_id = found_row[0]
                cur.execute("""
                    UPDATE menu_items
                    SET name = %s,
                        category_id = %s,
                        price = %s,
                        description = %s,
                        dietary_tags = %s::jsonb,
                        updated_at = NOW()
                    WHERE id = %s;
                """, (item["name"], cat_id, price, desc, json.dumps(item["tags"]), item_id))
                updated_count += 1
            else:
                # Insert new item
                new_id = str(uuid.uuid4())
                cur.execute("""
                    INSERT INTO menu_items (
                        id, category_id, name, description, price, image_url,
                        dietary_tags, available, created_at, updated_at, deleted_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s::jsonb, TRUE, NOW(), NOW(), NULL
                    );
                """, (
                    new_id, cat_id, item["name"], desc, price, item["image"],
                    json.dumps(item["tags"])
                ))
                active_map[norm(item["name"])] = (new_id, item["name"], cat_id)
                inserted_count += 1
                
        conn.commit()
        print(f"\n--- SUCCESS ---")
        print(f"Updated {updated_count} existing active items.")
        print(f"Inserted {inserted_count} new items.")
        
        # Verify total active items
        cur.execute("SELECT COUNT(*) FROM menu_items WHERE deleted_at IS NULL;")
        total_active = cur.fetchone()[0]
        print(f"Total active menu items now: {total_active}")
        
    except Exception as e:
        conn.rollback()
        print(f"ERROR: {e}")
        raise
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    apply_updates()
