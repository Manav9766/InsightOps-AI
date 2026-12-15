"""Exercise the built UI entry point and deterministic API with synthetic data."""
import base64
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

base = os.getenv("INSIGHTOPS_BASE", "http://127.0.0.1:8000")
auth = os.getenv("INSIGHTOPS_SMOKE_AUTH")
headers = {"Authorization": "Basic " + base64.b64encode(auth.encode()).decode()} if auth else {}

def fetch(path, data=None, content_type=None):
    extra = {"Content-Type": content_type} if content_type else {}
    with urlopen(Request(base + path, data=data, headers={**headers, **extra}), timeout=8) as response:
        return response.read()

assert b'<div id="root">' in fetch("/")
boundary = "insightops-smoke-7f2a"
sample = (Path(__file__).resolve().parents[1] / "sample_sales.csv").read_bytes()
form = (
    f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="sample_sales.csv"\r\n'
    f'Content-Type: text/csv\r\n\r\n'
).encode() + sample + f"\r\n--{boundary}--\r\n".encode()
upload = json.loads(fetch("/api/upload/csv", form, f"multipart/form-data; boundary={boundary}"))
dataset = upload["dataset"]
assert upload["profile"]["rows"] == 10 and "file_path" not in dataset, upload
question = json.dumps({"dataset_id": dataset["dataset_id"], "question": "Which region generated the highest revenue?"}).encode()
result = json.loads(fetch("/api/analysis/question", question, "application/json"))
assert "North" in str(result) and "110.25" in str(result), result
print("Built frontend, CSV upload, and deterministic analysis verified.")
