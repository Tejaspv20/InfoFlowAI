"""Test all InfoFlow AI API endpoints."""
import urllib.request
import json

BASE = "http://localhost:9000"
results = []

def get(path):
    r = urllib.request.urlopen(BASE + path)
    return json.loads(r.read())

def post(path, data):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    r = urllib.request.urlopen(req)
    return json.loads(r.read())

def test(name, fn):
    try:
        result = fn()
        results.append((name, "PASS", result))
        print(f"  PASS  {name}")
        return result
    except Exception as e:
        results.append((name, "FAIL", str(e)))
        print(f"  FAIL  {name} -> {e}")
        return None

print("=" * 60)
print("  InfoFlow AI — Full Endpoint Test Suite")
print("=" * 60)

# 1. Health
r = test("GET /api/health", lambda: get("/api/health"))
if r:
    print(f"         engine={r['engine']}, provider={r['llm_provider']}, key_set={r['api_key_configured']}")

# 2. Stats
r = test("GET /api/stats", lambda: get("/api/stats"))
if r:
    print(f"         docs={r['total_documents']}, chunks={r['total_chunks']}, cats={r['categories']}")

# 3. Categories
r = test("GET /api/categories", lambda: get("/api/categories"))
if r:
    cats = r["categories"]
    print(f"         {len(cats)} categories: {', '.join(cats[:5])}...")

# 4. Documents
r = test("GET /api/documents", lambda: get("/api/documents"))
if r:
    docs = r["documents"]
    print(f"         {len(docs)} documents loaded")
    for d in docs[:3]:
        print(f"           - {d['filename']} ({d['category']}, {d['chunk_count']} chunks)")

# 5. Analytics
test("GET /api/analytics", lambda: get("/api/analytics"))

# 6. Conversations list
test("GET /api/conversations", lambda: get("/api/conversations"))

# 7. Feedback
test("POST /api/feedback", lambda: post("/api/feedback", {"query": "test", "rating": "up", "comment": "testing"}))

# 8. Save conversation
test("POST /api/conversations", lambda: post("/api/conversations", {
    "session_id": "test-session-001",
    "messages": [{"role": "user", "content": "What is the leave policy?"},
                 {"role": "assistant", "content": "Here is the leave policy..."}]
}))

# 9. Get conversation
test("GET /api/conversations/{id}", lambda: get("/api/conversations/test-session-001"))

# 10. Chat (Groq LLM)
print("\n--- LLM Test (Groq API call) ---")
r = test("POST /api/chat", lambda: post("/api/chat", {"query": "What is the annual leave policy?"}))
if r:
    answer = r.get("answer", "")
    print(f"         response_time={r.get('response_time')}s, sources={r.get('chunks_retrieved')}")
    try:
        print(f"         answer preview: {answer[:150]}...")
    except UnicodeEncodeError:
        print(f"         answer preview: [Contains non-ascii characters, cannot display in this terminal]")

# 11. Frontend (HTML pages — just check HTTP 200, not JSON)
def check_html(path):
    r = urllib.request.urlopen(BASE + path)
    assert r.status == 200, f"Expected 200, got {r.status}"
    return {"status": r.status, "content_type": r.headers.get("content-type", "")}

test("GET / (index.html)", lambda: check_html("/"))

# 12. Analytics page
test("GET /analytics", lambda: check_html("/analytics"))

# Summary
print("\n" + "=" * 60)
passed = sum(1 for _, s, _ in results if s == "PASS")
failed = sum(1 for _, s, _ in results if s == "FAIL")
print(f"  RESULTS: {passed} passed, {failed} failed, {len(results)} total")
print("=" * 60)
