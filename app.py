import json
import re
import time
import urllib.error
import urllib.request

from flask import Flask, Response, jsonify, stream_with_context

app = Flask(__name__)
SOURCE_URL = "http://code.resty.rest:8818/outapi/AppleAccount/getCode3?id=4057215"

def extract_code(value):
    if isinstance(value, dict):
        for item in value.values():
            result = extract_code(item)
            if result:
                return result
    elif isinstance(value, list):
        for item in value:
            result = extract_code(item)
            if result:
                return result
    elif isinstance(value, str):
        match = re.search(r"\b\d{6}\b", value)
        if match:
            return match.group()
    elif isinstance(value, int):
        text = str(value)
        if len(text) == 6 and text.isdigit():
            return text
    return None

def fetch_code():
    try:
        with urllib.request.urlopen(SOURCE_URL, timeout=5) as response:
            body = response.read().decode()
    except urllib.error.URLError:
        return None, "upstream_unreachable"
    body = body.strip()
    match = re.search(r"\b\d{6}\b", body)
    if match:
        return match.group(), None
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return None, "invalid_response"
    code = extract_code(data)
    if code:
        return code, None
    return None, "code_not_found"

@app.route("/", methods=["GET"])
def index():
    return """<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Code Stream</title><style>body{font-family:system-ui,Arial,sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;background:#f5f5f5;margin:0}#code{font-size:6rem;letter-spacing:0.3rem;color:#222}</style></head><body><div id=\"code\">------</div><script>const target=document.getElementById('code');const source=new EventSource('/stream');source.onmessage=event=>{try{const payload=JSON.parse(event.data);if(payload.code){target.textContent=payload.code;}else if(payload.error){target.textContent=payload.error;}}catch(error){}};source.onerror=()=>{target.textContent='upstream_unreachable';};</script></body></html>"""

@app.route("/stream", methods=["GET"])
def stream():
    def generator():
        while True:
            code_value, error = fetch_code()
            payload = json.dumps({"code": code_value, "error": error})
            yield f"data: {payload}\n\n"
            time.sleep(2)
    return Response(stream_with_context(generator()), mimetype="text/event-stream")

@app.route("/code", methods=["GET"])
def code():
    code_value, error = fetch_code()
    if error:
        return jsonify({"error": error}), 502
    return jsonify({"code": code_value})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
