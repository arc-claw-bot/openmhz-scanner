# OpenMHz API Reference

## Endpoints

### Fetch recent calls
```
GET https://api.openmhz.com/{system}/calls?len={count}
```

Returns JSON with a `calls` array. Each call object:

```json
{
  "_id": "unique_call_id",
  "talkgroupNum": 1001,
  "time": "2024-03-12T14:30:00Z",
  "len": 12.5,
  "url": "https://media2.openmhz.com/..../audio.m4a",
  "emergency": false,
  "srcList": [{"tag": "Unit 12"}]
}
```

### Audio downloads
Audio URLs on `media2.openmhz.com` are **directly accessible** — no Cloudflare challenge.

## Cloudflare bypass

The API endpoint is behind Cloudflare. Direct `requests.get()` or plain `curl` often returns 403.

**Strategies (in order of reliability):**

1. **osascript + curl** (macOS only) — `do shell script "curl ..."` invokes curl through the macOS shell scripting bridge, which uses the system network stack and sometimes passes Cloudflare's bot detection.

2. **Direct curl** — works when Cloudflare has recently cleared the IP. Include realistic headers:
   ```
   User-Agent: Mozilla/5.0 (Macintosh; ...) Chrome/131.0.0.0
   Accept: application/json
   Referer: https://www.openmhz.com/
   ```

3. **Socket.IO live feed** — connect to `https://api.openmhz.com` via WebSocket. Emit a `start` event with the system short name. Calls arrive in real-time via `new message` events. **No Cloudflare issues** since WebSocket upgrades happen after the initial handshake.

4. **Cache fallback** — always cache the last successful API response to `/tmp/scanner_cache/calls.json`. If all fetch methods fail, use the cache.

## Socket.IO protocol

```python
import socketio
sio = socketio.Client()
sio.connect("https://api.openmhz.com", transports=["websocket", "polling"])

filter_set = {
    "filterCode": "",
    "filterType": "all",
    "filterName": "OpenMHz",
    "filterStarred": False,
    "shortName": "your_system_name"
}
sio.emit("start", json.dumps(filter_set))

@sio.on("new message")
def on_call(data):
    # data is a call object (same format as API response)
    pass
```
