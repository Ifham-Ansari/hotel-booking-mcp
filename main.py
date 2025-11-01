from pymongo import MongoClient, ReturnDocument
from openai import OpenAI
from dotenv import load_dotenv
from datetime import datetime, date
import os, json, uuid
from mcp.server.fastmcp import FastMCP
import asyncio

# setup
load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")
if not MONGO_URI or not OPENAI_KEY:
    raise RuntimeError("Set MONGO_URI and OPENAI_API_KEY in your .env")

client_mongo = MongoClient(MONGO_URI)
db = client_mongo["hotel_booking"]
rooms_col = db["rooms"]
client = OpenAI(api_key=OPENAI_KEY)

mcp = FastMCP(name="HotelMCP")
sessions = {}

DATE_FMT = "%Y-%m-%d"

# Utils
def to_iso_date(s):
    if not s: 
        return None
    s = s.strip()
    s = s.replace("/", "-")
    try:
        return datetime.strptime(s, DATE_FMT).date()
    except:
        pass
    for fmt in ("%m-%d-%Y", "%d-%m-%Y", "%b %d %Y", "%d %b %Y", "%B %d %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except:
            pass
    return None

def dates_overlap(a_start, a_end, b_start, b_end):
    return not (a_end <= b_start or b_end <= a_start)

def room_free_for_range(room_doc, check_in: date, check_out: date):
    for b in room_doc.get("bookings", []):
        bi = to_iso_date(b.get("check_in"))
        bo = to_iso_date(b.get("check_out"))
        if bi and bo and dates_overlap(check_in, check_out, bi, bo):
            return False
    return True

# Tools
@mcp.tool()
def check_availability(guests: int, check_in: str, check_out: str):
    ci, co = to_iso_date(check_in), to_iso_date(check_out)
    if not ci or not co or ci >= co:
        return {"reply": "Invalid dates. Please provide valid check-in and check-out."}

    available_rooms = [
        f"Room {r['room_number']} (Capacity: {r.get('capacity',0)}, Price: {r.get('price','?')})"
        for r in rooms_col.find({"capacity": {"$gte": guests}})
        if room_free_for_range(r, ci, co)
    ]

    if not available_rooms:
        return {"reply": "No rooms available for the selected dates."}

    return {"reply": "Available rooms:\n" + "\n".join(available_rooms)}

@mcp.tool()
def room_status(room_number: int):
    room = rooms_col.find_one({"room_number": room_number})
    if not room:
        return {"reply": f"Room {room_number} does not exist."}

    today = date.today()
    is_booked = any(
        to_iso_date(b.get("check_in")) <= today < to_iso_date(b.get("check_out"))
        for b in room.get("bookings", [])
    )

    return {"reply": f"Room {room_number} is {'booked' if is_booked else 'available'}."}

@mcp.tool()
def detect_intent(message: str):
    """Detect user intent: booking, availability, room status, or general."""
    msg = message.lower()
    if "status of room" in msg or "room status" in msg:
        return "status"
    if "available" in msg or "availability" in msg:
        return "availability"
    if "book" in msg or "reserve" in msg:
        return "booking"
    return "general"

@mcp.tool()
def book_room(guest_name: str, phone: str, guests: int, check_in: str, check_out: str):
    ci, co = to_iso_date(check_in), to_iso_date(check_out)
    if not ci or not co or ci >= co:
        return {"reply": "Invalid dates."}
    exact = None
    for r in rooms_col.find({"capacity": guests}).sort([("price", 1)]):
        if room_free_for_range(r, ci, co):
            exact = r
            break
    if exact:
        booking_obj = {
            "guest_name": guest_name,
            "phone": phone,
            "check_in": check_in,
            "check_out": check_out,
            "booked_at": datetime.utcnow().isoformat()
        }
        rooms_col.find_one_and_update(
            {"_id": exact["_id"]},
            {"$push": {"bookings": booking_obj}, "$set": {"is_available": False}},
            return_document=ReturnDocument.AFTER
        )
        return {"reply": f"Booking confirmed! Room {exact['room_number']} is reserved."}
    return {"reply": "No available rooms for the selected criteria."}

BOOKING_PROMPT = """
You are a friendly hotel booking agent. Speak like a human (casual, polite).
Collect guest_name, phone, number of guests, check-in, and check-out.
Never expose raw JSON.
Confirm bookings politely mentioning the room number when done.
"""

AVAILABILITY_PROMPT = """
You are a friendly hotel booking agent. Speak like a human (casual, polite).
Collect number of guests, check-in date, and check-out date to check availability.
Never ask for guest_name or phone.
Respond naturally and politely.
"""

STATUS_PROMPT = """
You are a friendly hotel booking agent. Speak like a human (casual, polite).
Collect only the room_number to check the status.
Reply naturally with 'booked' or 'available'.
Do NOT ask for guest_name or other details.
Never expose raw JSON.
"""

GENERAL_PROMPT = """
You are a friendly hotel booking agent. Speak like a human (casual, polite).
Greet the user naturally and respond politely.
Do NOT ask for any booking or room info unless user explicitly asks.
"""

TOOLS = {
    "check_availability": check_availability,
    "room_status": room_status,
    "book_room": book_room
}


@mcp.tool()
async def chat(message: str, session_id: str = None):
    """Main conversational agent entrypoint with intent-aware prompts and safe tool execution."""
    intent = detect_intent(message)

    if not session_id:
        session_id = str(uuid.uuid4())

    # Initialize session if new
    if session_id not in sessions:
        if intent == "booking":
            system_prompt = BOOKING_PROMPT
        elif intent == "availability":
            system_prompt = AVAILABILITY_PROMPT
        elif intent == "status":
            system_prompt = STATUS_PROMPT
        else:
            system_prompt = GENERAL_PROMPT
        sessions[session_id] = [{"role": "system", "content": system_prompt}]

    # Append user message
    sessions[session_id].append({"role": "user", "content": message})
    messages_for_openai = sessions[session_id]

    tools_list = await mcp.list_tools()

    # Call GPT
    resp = await asyncio.to_thread(
        client.chat.completions.create,
        model="gpt-4o-mini",
        messages=messages_for_openai,
        tools=[{"type": "function", "function": t} for t in tools_list],
        tool_choice="auto",
        temperature=0.2,
        max_tokens=600
    )

    choice = resp.choices[0].message

    # Handle tool calls
    if choice.tool_calls:
        tool_call = choice.tool_calls[0]
        tool_name = tool_call.function.name
        try:
            tool_args = json.loads(tool_call.function.arguments)
        except:
            tool_args = {}

        # ===== Validate/fill missing arguments =====
        if tool_name == "check_availability":
            for key in ["guests", "check_in", "check_out"]:
                if key not in tool_args:
                    import re
                    if key == "guests":
                        match = re.search(r'(\d+)\s*(?:people|guests|persons)', message)
                        tool_args[key] = int(match.group(1)) if match else 1
                    elif key == "check_in":
                        match = re.search(r'(\d{1,2}/\d{1,2}/\d{2,4})', message)
                        tool_args[key] = match.group(1) if match else None
                    elif key == "check_out":
                        matches = re.findall(r'(\d{1,2}/\d{1,2}/\d{2,4})', message)
                        tool_args[key] = matches[1] if len(matches) > 1 else None
        elif tool_name == "room_status" and "room_number" not in tool_args:
            import re
            match = re.search(r'\b\d+\b', message)
            tool_args["room_number"] = int(match.group()) if match else None

        # ===== Call tool safely =====
        try:
            result = TOOLS[tool_name](**tool_args)
        except Exception as e:
            result = {"reply": f"Error calling {tool_name}: {str(e)}"}

        # Append tool call & result to session
        sessions[session_id].append(choice.model_dump(exclude_none=True))
        sessions[session_id].append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "name": tool_name,
            "content": json.dumps(result)
        })

        # Generate follow-up message
        followup = await asyncio.to_thread(
            client.chat.completions.create,
            model="gpt-4o-mini",
            messages=sessions[session_id] + [{
                "role": "system",
                "content": "Format tool result nicely. Confirm bookings, mention room numbers. No raw JSON."
            }],
            temperature=0.2,
            max_tokens=400
        )

        reply = followup.choices[0].message.content
    else:
        reply = choice.content

    # Append GPT reply to session
    sessions[session_id].append({"role": "assistant", "content": reply})
    return {"reply": reply, "session_id": session_id}



if __name__ == "__main__":
    mcp.run()
