from main import room_status, check_availability, book_room

# Test room_status
res = room_status(101)
print(res)

# Test availability
res = check_availability(2, "2025-10-01", "2025-10-05")
print(res)

# Test booking
res = book_room("John Doe", "1234567890", 2, "2025-10-01", "2025-10-05")
print(res)
