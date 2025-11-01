from main import room_status, check_availability, book_room,chat

prompt = "what is the status of room 104"
res = chat(prompt)
print(prompt)
print(res['reply'])