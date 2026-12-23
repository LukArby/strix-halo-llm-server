# 07 — Behind a reverse proxy

If the API is published through a reverse proxy on another host, `llama-server` cannot listen on `127.0.0.1` only: set `LLAMA_BIND=0.0.0.0` in `.env` and restrict the port with the firewall ([08](08-docker-firewall.md)). Access control is done by the firewall, not by the bind address.

## Traefik (file provider)

Example with the proxy on `192.0.2.49` and this machine on `192.0.2.50`:

```yaml
http:
  routers:
    llm:
      rule: "Host(`llm.example.com`)"
      entryPoints:
        - websecure
      service: llm
      middlewares:
        - llm-headers
      tls: {}

  services:
    llm:
      loadBalancer:
        serversTransport: llmTransport
        passHostHeader: true
        responseForwarding:
          flushInterval: "-1"
        servers:
          - url: "http://192.0.2.50:8080"

  middlewares:
    llm-headers:
      headers:
        customRequestHeaders:
          X-Forwarded-Proto: "https"
        contentTypeNosniff: true
        frameDeny: true
        referrerPolicy: same-origin

  serversTransports:
    llmTransport:
      forwardingTimeouts:
        dialTimeout: "30s"
        responseHeaderTimeout: "600s"
        idleConnTimeout: "600s"
```

### The two settings an LLM backend needs

| Setting | Why |
|---|---|
| `flushInterval: "-1"` | turns off Traefik's buffering. Without it, SSE streaming arrives in blocks or all at the end instead of token by token |
| `responseHeaderTimeout: "600s"` | with a long context, prompt processing can take minutes before the first token. With the defaults Traefik would close the connection |

## Test

```bash
# plain completion
curl -s https://llm.example.com/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $LLAMA_API_KEY" \
  -d '{"model":"qwen4-35b","messages":[{"role":"user","content":"hello"}],"max_tokens":100}' \
  | jq -r '.choices[0].message.content'

# streaming: it must arrive progressively, not all at the end
curl -N -s https://llm.example.com/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $LLAMA_API_KEY" \
  -d '{"model":"qwen4-35b","messages":[{"role":"user","content":"count from 1 to 20"}],"max_tokens":200,"stream":true}'
```

## Things to know

- **Authentication**: `/health` and `/v1/models` stay public, inference requires the API key. Whoever reaches the proxy can list the models.
- **CORS**: `llama-server` warns at startup that it accepts every origin. The firewall mitigates it; it does not solve it.
- **Language**: with short prompts a model can mistake one language for a related one and answer in that. Fix the language in the client's system prompt.
