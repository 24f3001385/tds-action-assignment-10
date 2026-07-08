import time
import uuid
from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse

app = FastAPI()

# --- CONFIGURATION ---
ALLOWED_ORIGINS = {
    "https://exam.sanand.workers.dev/tds-2026-05-ga2",
    # Add the exam page origin here if it differs (e.g., "https://grader.example.com")
}
YOUR_EMAIL = "24f3001385@ds.study.iitm.ac.in"  # Replace with your actual logged-in email
RATE_LIMIT_WINDOW = 10.0  # seconds
RATE_LIMIT_BUCKET = 12    # max requests

# In-memory store for rate limiting: {client_id: [timestamp1, timestamp2, ...]}
rate_limit_store = {}

# --- MIDDLEWARE 1 & 2 & 3 COMBINED/ORDERED ---
@app.middleware("http")
async def custom_middleware_stack(request: Request, call_next):
    # 1. CORS Preflight & Origin Verification
    origin = request.headers.get("origin")
    
    # Handle preflight (OPTIONS) requests
    if request.method == "OPTIONS":
        response = Response()
        if origin in ALLOWED_ORIGINS or (origin and "localhost" in origin): # fallback safety
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "X-Request-ID, X-Client-Id, Content-Type"
            return response
        return Response(status_code=status.HTTP_400_BAD_REQUEST)

    # 2. Request-Context Propagation (X-Request-ID)
    request_id = request.headers.get("X-Request-ID")
    if not request_id:
        request_id = str(uuid.uuid4())
    
    # 3. Per-Client Rate Limiting
    client_id = request.headers.get("X-Client-Id")
    if client_id:
        now = time.time()
        # Initialize or clean up old timestamps outside the 10s window
        user_timestamps = rate_limit_store.get(client_id, [])
        user_timestamps = [t for t in user_timestamps if now - t < RATE_LIMIT_WINDOW]
        
        if len(user_timestamps) >= RATE_LIMIT_BUCKET:
            # Build rate-limit failure response with correct CORS headers if valid
            response = JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded"}
            )
            response.headers["X-Request-ID"] = request_id
            if origin in ALLOWED_ORIGINS:
                response.headers["Access-Control-Allow-Origin"] = origin
            return response
        
        # Record the current request timestamp
        user_timestamps.append(now)
        rate_limit_store[client_id] = user_timestamps

    # Inject request_id into state so the route can access it if needed
    request.state.request_id = request_id

    # Process the request
    response = await call_next(request)

    # Inject Headers into Response
    response.headers["X-Request-ID"] = request_id
    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin

    return response

# --- ENDPOINTS ---
@app.get("/ping")
async def ping(request: Request):
    return {
        "email": YOUR_EMAIL,
        "request_id": request.state.request_id
    }