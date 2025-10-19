# OpenAI API Proxy

A lightweight FastAPI-based proxy server that intercepts and forwards OpenAI API requests. Perfect for debugging, logging, monitoring, or modifying API interactions between your application and OpenAI.

## Features

- ✅ Proxies all OpenAI API endpoints (`/v1/*`)
- ✅ Full support for Responses API and streaming (SSE)
- ✅ Beautiful formatted request/response logging to stdout
- ✅ Flexible authentication (environment variable or request headers)
- ✅ Easy to extend and customize
- ✅ No database required - just Python and FastAPI

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables

The server uses a `.env` file to store configuration. This file is NOT tracked in git (for security) and must be created manually.

**Step 1: Copy the example file**
```bash
cp .env.example .env
```

**Step 2: Edit the `.env` file**

Open `.env` in your text editor and configure:

```bash
# REQUIRED: Your OpenAI API key
# Get it from: https://platform.openai.com/api-keys
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# OPTIONAL: Server port (defaults to 3000 if not set)
PORT=3000
```

**How it works:**
- `.env.example` is a template file committed to git that shows what variables are needed
- `.env` is your actual configuration file with real secrets (ignored by git)
- The `python-dotenv` library loads these variables automatically when the server starts
- If you don't set `PORT`, it defaults to 3000
- If you don't set `OPENAI_API_KEY`, the server will use the API key from your request's Authorization header instead

### 3. Run the Server

```bash
python main.py
```

Or using uvicorn directly:

```bash
uvicorn main:app --host 0.0.0.0 --port 3000 --reload
```

The server will start on `http://localhost:3000`

## Usage

### Configure Your Client

Update your application to point to the proxy server instead of OpenAI directly.

**Swift Example:**
```swift
// Instead of: https://api.openai.com/v1
// Use: http://localhost:3000/v1

let configuration = OpenAI.Configuration(
    apiKey: "your-api-key",
    apiHost: "localhost:3000",
    apiScheme: "http"
)
```

**Python Example:**
```python
from openai import OpenAI

client = OpenAI(
    api_key="your-api-key",
    base_url="http://localhost:3000/v1"
)
```

**JavaScript/Node.js Example:**
```javascript
import OpenAI from 'openai';

const openai = new OpenAI({
  apiKey: 'your-api-key',
  baseURL: 'http://localhost:3000/v1',
});
```

**cURL Example:**
```bash
curl http://localhost:3000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -d '{"model": "gpt-4", "messages": [{"role": "user", "content": "Hello!"}]}'
```

### Supported Endpoints

The proxy supports **all** OpenAI API endpoints:

- `POST /v1/chat/completions` - Chat completions (with streaming support)
- `POST /v1/responses` - Responses API (beta)
- `POST /v1/completions` - Legacy text completions
- `POST /v1/embeddings` - Generate embeddings
- `POST /v1/images/generations` - DALL-E image generation
- `GET /v1/models` - List available models
- `GET /v1/models/{model_id}` - Get specific model info
- All other `/v1/*` endpoints are automatically proxied

### Health Check

- `GET /` - Basic health check
- `GET /health` - Detailed health check

## Authentication

The proxy supports two authentication methods:

1. **Environment Variable**: Set `OPENAI_API_KEY` in `.env` file
2. **Request Header**: Pass `Authorization: Bearer sk-...` in your requests

The request header takes precedence over the environment variable.

## Logging

The server prints all requests and responses to stdout in a formatted, easy-to-read style:

**What you'll see:**
- 📤 **Outgoing Requests**: Method, URL, headers (with masked API key), and full request body
- 📥 **Responses**: Status code, response headers, and complete response body
- 🔄 **Streaming**: Real-time display of SSE chunks as they arrive from OpenAI
- ⚠️ **Errors**: Full error messages and stack traces

**Example output:**
```
================================================================================

📤 OUTGOING REQUEST TO OPENAI
Method: POST
URL: https://api.openai.com/v1/chat/completions

Headers:
{
  "Authorization": "Bearer sk-...***",
  "Content-Type": "application/json"
}

Request Body:
{
  "model": "gpt-4",
  "messages": [...]
}

================================================================================

📥 RESPONSE FROM OPENAI
Status Code: 200
...
```

## Customization

You can customize the proxy behavior by modifying `main.py`:

- Add request/response transformations in the `proxy_request()` function
- Add custom middleware for authentication, rate limiting, etc.
- Store requests/responses to a database
- Add caching layer
- Implement usage tracking

## Development

Run with auto-reload during development:

```bash
uvicorn main:app --reload --log-level debug
```

## Production Deployment

For production, consider:

1. Using a production ASGI server like Gunicorn with Uvicorn workers
2. Setting up HTTPS with a reverse proxy (nginx, Caddy)
3. Adding rate limiting and authentication middleware
4. Implementing proper error handling and monitoring
5. Using environment-specific configuration

Example production command:

```bash
gunicorn main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:3000
```

## Use Cases

- **Debugging**: See exactly what your app is sending/receiving from OpenAI
- **Monitoring**: Track API usage and costs in real-time
- **Testing**: Mock responses or modify requests during development
- **Analytics**: Log all interactions for analysis
- **Cost Control**: Add rate limiting or request filtering
- **Development**: Work with OpenAI API locally before deploying

## Contributing

Contributions are welcome! Feel free to:
- Report bugs
- Suggest features
- Submit pull requests
- Improve documentation

## License

MIT
