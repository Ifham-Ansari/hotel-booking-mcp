from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
import asyncio
import sys
import json
from contextlib import AsyncExitStack
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
import nest_asyncio
from openai import OpenAI
from dotenv import load_dotenv
import os
from datetime import datetime, date

load_dotenv()

# Allow nested event loops
nest_asyncio.apply()

app = Flask(__name__)
CORS(app)

# OpenAI client for the agent
openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class HotelBookingAgent:
    def __init__(self):
        self.session = None
        self.exit_stack = None
        self.sessions_context = {}  # Store conversation context per session
        
    async def initialize_mcp(self):
        """Initialize the MCP client connection"""
        print("⚡ Trying to start MCP server (main.py)...")

        try:
            self.exit_stack = AsyncExitStack()
            
            server_params = StdioServerParameters(
                command=sys.executable,
                args=["main.py"]
            )
            
            stdio_transport = await self.exit_stack.enter_async_context(
                stdio_client(server_params)
            )
            read, write = stdio_transport
            
            self.session = await self.exit_stack.enter_async_context(
                ClientSession(read, write)
            )
            
            await self.session.initialize()
            print("✅ MCP Hotel Agent connected successfully")
            return True
            
        except Exception as e:
            print(f"❌ Failed to initialize MCP client: {e}")
            return False
    
    async def call_tool_async(self, tool_name, arguments):
        """Call MCP tool asynchronously"""
        if not self.session:
            raise Exception("MCP session not initialized")
        
        try:
            response = await self.session.call_tool(tool_name, arguments)
            if hasattr(response, 'content') and response.content:
                result_text = response.content[0].text if hasattr(response.content[0], 'text') else str(response.content[0])
                return json.loads(result_text)
            return response
        except Exception as e:
            raise Exception(f"Tool call failed: {str(e)}")
    
    def call_tool(self, tool_name, arguments):
        """Synchronous wrapper for async tool calls"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(self.call_tool_async(tool_name, arguments))
        finally:
            loop.close()

    def process_message(self, message, session_id):
        """Process user message and generate AI response with tool calls"""
        
        # Get or create session context
        if session_id not in self.sessions_context:
            self.sessions_context[session_id] = {
                "messages": [],
                "booking_context": {}
            }
        
        session_ctx = self.sessions_context[session_id]
        
        # Add user message to context
        session_ctx["messages"].append({
            "role": "user", 
            "content": message
        })
        
        # Define available tools for the AI
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "check_availability",
                    "description": "Check available rooms for given dates and number of guests",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "guests": {"type": "integer", "description": "Number of guests"},
                            "check_in": {"type": "string", "description": "Check-in date in YYYY-MM-DD format"},
                            "check_out": {"type": "string", "description": "Check-out date in YYYY-MM-DD format"}
                        },
                        "required": ["guests", "check_in", "check_out"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "room_status",
                    "description": "Check the status and booking history of a specific room",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "room_number": {"type": "integer", "description": "Room number to check"}
                        },
                        "required": ["room_number"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "book_room",
                    "description": "Book a room for a guest",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "guest_name": {"type": "string", "description": "Full name of the guest"},
                            "phone": {"type": "string", "description": "Phone number of the guest"},
                            "guests": {"type": "integer", "description": "Number of guests"},
                            "check_in": {"type": "string", "description": "Check-in date in YYYY-MM-DD format"},
                            "check_out": {"type": "string", "description": "Check-out date in YYYY-MM-DD format"}
                        },
                        "required": ["guest_name", "phone", "guests", "check_in", "check_out"]
                    }
                }
            }
        ]
        
        # System prompt for the hotel booking agent
        system_message = {
            "role": "system",
            "content": """You are a friendly and helpful hotel booking assistant. Your role is to:

1. Help guests find available rooms based on their preferences
2. Provide room status information when asked
3. Complete bookings with guest details
4. Be conversational, warm, and professional
5. Ask for missing information when needed for bookings
6. Use emojis to make conversations more engaging

When users ask about:
- Room availability: Use check_availability tool
- Specific room status: Use room_status tool  
- Making a booking: Use book_room tool (collect all required info first)

Always be helpful and guide users through the booking process step by step.
Current date for reference: """ + datetime.now().strftime("%Y-%m-%d")
        }
        
        # Prepare messages for OpenAI
        messages = [system_message] + session_ctx["messages"][-10:]  # Keep last 10 messages for context
        
        try:
            # Call OpenAI with tools
            response = openai_client.chat.completions.create(
                model="gpt-4",
                messages=messages,
                tools=tools,
                tool_choice="auto",
                temperature=0.7
            )
            
            assistant_message = response.choices[0].message
            
            # Check if AI wants to call tools
            if assistant_message.tool_calls:
                # Add AI message with tool calls to context
                session_ctx["messages"].append({
                    "role": "assistant",
                    "content": assistant_message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        } for tc in assistant_message.tool_calls
                    ]
                })
                
                # Execute tool calls
                tool_results = []
                for tool_call in assistant_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)
                    
                    print(f"🔧 Calling {function_name} with {function_args}")
                    
                    # Call the actual MCP tool
                    result = self.call_tool(function_name, function_args)
                    
                    # Add tool result to messages
                    session_ctx["messages"].append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })
                    
                    tool_results.append(result)
                
                # Get final response after tool calls
                final_response = openai_client.chat.completions.create(
                    model="gpt-4",
                    messages=[system_message] + session_ctx["messages"][-15:],  # Include tool results
                    temperature=0.7
                )
                
                final_message = final_response.choices[0].message.content
                
            else:
                final_message = assistant_message.content
            
            # Add final response to context
            session_ctx["messages"].append({
                "role": "assistant",
                "content": final_message
            })
            
            return final_message
            
        except Exception as e:
            print(f"❌ Error processing message: {e}")
            return f"I apologize, but I encountered an error: {str(e)}. Please try again."

# Global agent instance
hotel_agent = HotelBookingAgent()

@app.route('/')
def index():
    """Serve the main page"""
    return render_template_string(open('index.html').read())

@app.route('/styles.css')
def styles():
    """Serve CSS file"""
    return render_template_string(open('styles.css').read()), 200, {'Content-Type': 'text/css'}

@app.route('/script.js')
def script():
    """Serve JS file"""
    return render_template_string(open('script.js').read()), 200, {'Content-Type': 'application/javascript'}

@app.route('/api/agent', methods=['POST'])
def chat_with_agent():
    """Main chat endpoint"""
    try:
        data = request.get_json()
        message = data.get('message', '')
        session_id = data.get('session_id', 'default')
        
        if not message:
            return jsonify({"error": "Message is required"}), 400
        
        # Process message with AI agent
        reply = hotel_agent.process_message(message, session_id)
        
        return jsonify({"reply": reply})
        
    except Exception as e:
        print(f"❌ Chat error: {e}")
        return jsonify({
            "reply": "I'm sorry, I'm having technical difficulties. Please try again in a moment."
        }), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "ok", "message": "Hotel Booking Agent is running"})

if __name__ == '__main__':
    print("🏨 Starting Hotel Booking AI Agent...")
    print("🤖 Initializing AI agent with MCP tools...")
    
    # Initialize MCP client
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    success = loop.run_until_complete(hotel_agent.initialize_mcp())
    loop.close()
    
    if not success:
        print("❌ Failed to initialize MCP client. Exiting...")
        exit(1)
    
    print("✅ AI Agent ready!")
    print("🌐 Server running on http://localhost:5000")
    print("💬 Open your browser to start chatting with the AI agent")
    
    app.run(debug=True, host='0.0.0.0', port=5000)