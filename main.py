import os
import logging
import json
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import StreamingResponse, JSONResponse
import httpx
from dotenv import load_dotenv

# Load environment variables from .env file in the same directory as this script
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def print_separator():
    """Print a visual separator"""
    print("\n" + "="*80 + "\n")


def safe_json_dumps(obj, indent=2):
    """Safely convert object to JSON string, handling non-serializable types"""
    try:
        return json.dumps(obj, indent=indent, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(obj)

app = FastAPI(title="OpenAI Proxy Server")

# OpenAI API configuration
OPENAI_API_BASE = "https://api.openai.com/v1"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Debug: Print the loaded values at startup
print(f"🔧 Configuration loaded:")
print(f"   .env file path: {env_path}")
print(f"   .env file exists: {env_path.exists()}")
print(f"   OPENAI_API_KEY loaded: {'✅ Yes' if OPENAI_API_KEY else '❌ No'}")
if OPENAI_API_KEY:
    print(f"   API Key (masked): {OPENAI_API_KEY[:10]}...{OPENAI_API_KEY[-4:]}")
print(f"   PORT: {os.getenv('PORT', '3000 (default)')}")
print()

if not OPENAI_API_KEY:
    logger.warning("⚠️  OPENAI_API_KEY not set in environment variables")
    logger.warning(f"   Looking for .env file at: {env_path.absolute()}")
    logger.warning("   The server will use the API key from request Authorization headers instead.")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {"status": "ok", "service": "OpenAI Proxy Server"}


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}


async def proxy_request(
    request: Request,
    path: str,
    authorization: Optional[str] = Header(None)
):
    """
    Generic proxy function that forwards requests to OpenAI API
    Supports both regular and streaming responses
    """
    # Use the authorization header from the request, or fall back to environment variable
    api_key = None
    if authorization:
        if authorization.startswith("Bearer "):
            api_key = authorization
        else:
            api_key = f"Bearer {authorization}"
    elif OPENAI_API_KEY:
        api_key = f"Bearer {OPENAI_API_KEY}"
    else:
        raise HTTPException(status_code=401, detail="No API key provided")

    # Get request body
    try:
        body = await request.json()
    except Exception:
        body = None

    # Build headers
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }

    # Add any additional headers from the original request
    # Important: preserve headers like OpenAI-Beta for Responses API
    # Skip headers that would cause issues
    skip_headers = {"host", "authorization", "content-length", "content-type"}
    for header_name, header_value in request.headers.items():
        if header_name.lower() not in skip_headers:
            headers[header_name] = header_value

    # Build the target URL
    url = f"{OPENAI_API_BASE}/{path}"

    # Print request details to stdout
    print_separator()
    print("📤 OUTGOING REQUEST TO OPENAI")
    print(f"Method: {request.method}")
    print(f"URL: {url}")
    print(f"\nHeaders:")
    # Mask the API key in output
    masked_headers = headers.copy()
    if "Authorization" in masked_headers:
        masked_headers["Authorization"] = "Bearer sk-...***"
    print(safe_json_dumps(masked_headers))
    print(f"\nRequest Body:")
    print(safe_json_dumps(body))
    print_separator()

    # Make the request to OpenAI
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            # Check if this is a streaming request
            # Note: stream_options with include_usage doesn't make it streaming
            is_streaming = False
            if body and isinstance(body, dict):
                # Check for explicit stream parameter
                stream_param = body.get("stream", False)
                if stream_param is True or stream_param == "true":
                    is_streaming = True

            if is_streaming:
                # Handle streaming response (SSE)
                print("📥 STREAMING RESPONSE FROM OPENAI (chunks will be printed as they arrive)")
                print_separator()

                async def stream_generator():
                    async with client.stream(
                        method=request.method,
                        url=url,
                        headers=headers,
                        json=body,
                        params=dict(request.query_params)
                    ) as response:
                        if response.status_code != 200:
                            error_text = await response.aread()
                            print(f"❌ Error Status: {response.status_code}")
                            print(f"Error: {error_text}")
                            print_separator()
                            logger.error(f"OpenAI API error: {response.status_code} - {error_text}")
                            yield f"data: {error_text}\n\n"
                            return

                        print(f"✅ Response Status: {response.status_code}")
                        print("Stream chunks:")

                        async for chunk in response.aiter_bytes():
                            # Print each chunk (decoded if possible)
                            try:
                                chunk_str = chunk.decode('utf-8')
                                print(chunk_str, end='', flush=True)
                            except:
                                print(f"[Binary chunk: {len(chunk)} bytes]")
                            yield chunk

                        print("\n[Stream complete]")
                        print_separator()

                return StreamingResponse(
                    stream_generator(),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                    }
                )
            else:
                # Handle regular request (including Responses API)
                response = await client.request(
                    method=request.method,
                    url=url,
                    headers=headers,
                    json=body,
                    params=dict(request.query_params)
                )

                # Get response data
                response_json = response.json()
                response_headers = dict(response.headers)

                # Print response details to stdout
                print("📥 RESPONSE FROM OPENAI")
                print(f"Status Code: {response.status_code}")
                print(f"\nResponse Headers:")
                print(safe_json_dumps(response_headers))
                print(f"\nResponse Body:")
                print(safe_json_dumps(response_json))
                print_separator()

                # Remove headers that FastAPI will recalculate
                headers_to_remove = {"content-length", "content-encoding", "transfer-encoding"}
                filtered_headers = {
                    k: v for k, v in response_headers.items()
                    if k.lower() not in headers_to_remove
                }

                # Return the response with filtered headers
                return JSONResponse(
                    content=response_json,
                    status_code=response.status_code,
                    headers=filtered_headers
                )

        except httpx.TimeoutException:
            logger.error("Request to OpenAI API timed out")
            raise HTTPException(status_code=504, detail="Request to OpenAI API timed out")
        except Exception as e:
            logger.error(f"Error proxying request: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Error proxying request: {str(e)}")


# OpenAI API endpoints
@app.api_route("/v1/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_v1(path: str, request: Request, authorization: Optional[str] = Header(None)):
    """Proxy all /v1/* requests to OpenAI"""
    return await proxy_request(request, path, authorization)


@app.post("/chat/completions")
async def chat_completions(request: Request, authorization: Optional[str] = Header(None)):
    """Proxy chat completions requests"""
    return await proxy_request(request, "chat/completions", authorization)


@app.post("/completions")
async def completions(request: Request, authorization: Optional[str] = Header(None)):
    """Proxy completions requests"""
    return await proxy_request(request, "completions", authorization)


@app.post("/embeddings")
async def embeddings(request: Request, authorization: Optional[str] = Header(None)):
    """Proxy embeddings requests"""
    return await proxy_request(request, "embeddings", authorization)


@app.get("/models")
async def list_models(request: Request, authorization: Optional[str] = Header(None)):
    """Proxy list models request"""
    return await proxy_request(request, "models", authorization)


@app.get("/models/{model_id}")
async def get_model(model_id: str, request: Request, authorization: Optional[str] = Header(None)):
    """Proxy get model request"""
    return await proxy_request(request, f"models/{model_id}", authorization)


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 3000))
    uvicorn.run(app, host="0.0.0.0", port=port)
