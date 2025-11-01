from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from main import chat

app = FastAPI()

# Serve static files under /static
app.mount("/static", StaticFiles(directory="static", html=False), name="static")

# Serve index.html at root
INDEX_FILE = Path(__file__).parent / "index.html"

@app.get("/", response_class=HTMLResponse)
async def get_index():
    return INDEX_FILE.read_text(encoding="utf-8")

@app.post("/api/mcp")
async def api_agent(request: Request):
    data = await request.json()
    message = data.get("message", "")
    session_id = data.get("session_id")
    result = await chat(message=message, session_id=session_id)  # use await
    return JSONResponse(result)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app)
