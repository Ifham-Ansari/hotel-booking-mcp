from pymongo import MongoClient

MONGO_URI = "mongodb+srv://ifhamansari933_db_user:V79KQLbzrmUOumUO@agenticaicluster.ph6meqr.mongodb.net/?retryWrites=true&w=majority&appName=AgenticAICluster"

client = MongoClient(MONGO_URI)
db = client["hotel_booking"]  
rooms = db["rooms"]            

print("Connected to MongoDB Atlas!")


rooms.delete_many({})

sample_rooms = [
    {
        "room_number": 101,
        "room_type": "Deluxe",
        "capacity": 2,
        "price": 5000,
        "is_available": False,
        "features": ["WiFi", "Air Conditioning", "TV", "Mini Bar"],
        "bookings": [
            {"guest_name": "Ali Khan", "check_in": "2025-09-23", "check_out": "2025-09-25"}
        ]
    },
    {
        "room_number": 102,
        "room_type": "Standard",
        "capacity": 3,
        "price": 3500,
        "is_available": True,
        "features": ["WiFi", "Fan", "TV"],
        "bookings": []
    },
    {
        "room_number": 103,
        "room_type": "Suite",
        "capacity": 4,
        "price": 8000,
        "is_available": False,
        "features": ["WiFi", "Air Conditioning", "Kitchenette", "Balcony"],
        "bookings": [
            {"guest_name": "Sara Ahmed", "check_in": "2025-09-23", "check_out": "2025-09-25"}
        ]
    },
    {
        "room_number": 104,
        "room_type": "Single",
        "capacity": 1,
        "price": 2000,
        "is_available": True,
        "features": ["WiFi"],
        "bookings": []
    },
    {
        "room_number": 105,
        "room_type": "Deluxe",
        "capacity": 5,
        "price": 7500,
        "is_available": True,
        "features": ["WiFi", "Air Conditioning", "TV"],
        "bookings": []
    # },
    # {
    #     "room_number": 106,
    #     "room_type": "Standard",
    #     "capacity": 2,
    #     "price": 3000,
    #     "is_available": False,
    #     "features": ["WiFi", "Fan"],
    #     "bookings": [
    #         {"guest_name": "Usman Ali", "check_in": "2025-09-20", "check_out": "2025-09-22"}
    #     ]
    # },
    # {
    #     "room_number": 107,
    #     "room_type": "Suite",
    #     "capacity": 5,
    #     "price": 9500,
    #     "is_available": True,
    #     "features": ["WiFi", "Air Conditioning", "Jacuzzi", "Balcony"],
    #     "bookings": []
    # },
    # {
    #     "room_number": 108,
    #     "room_type": "Deluxe",
    #     "capacity": 3,
    #     "price": 6000,
    #     "is_available": True,
    #     "features": ["WiFi", "TV", "Mini Bar"],
    #     "bookings": []
    # },
    # {
    #     "room_number": 109,
    #     "room_type": "Standard",
    #     "capacity": 1,
    #     "price": 2500,
    #     "is_available": True,
    #     "features": ["WiFi"],
    #     "bookings": []
    # },
    # {
    #     "room_number": 110,
    #     "room_type": "Suite",
    #     "capacity": 4,
    #     "price": 8700,
    #     "is_available": False,
    #     "features": ["WiFi", "Air Conditioning", "TV", "Balcony"],
    #     "bookings": [
    #         {"guest_name": "Hina Malik", "check_in": "2025-09-18", "check_out": "2025-09-21"}
    #     ]
    # },
    # {
    #     "room_number": 111,
    #     "room_type": "Single",
    #     "capacity": 1,
    #     "price": 1900,
    #     "is_available": True,
    #     "features": ["WiFi", "Fan"],
    #     "bookings": []
    # },
    # {
    #     "room_number": 112,
    #     "room_type": "Deluxe",
    #     "capacity": 2,
    #     "price": 5700,
    #     "is_available": True,
    #     "features": ["WiFi", "Air Conditioning"],
    #     "bookings": []
    }
]

rooms.insert_many(sample_rooms)

print("Done")
