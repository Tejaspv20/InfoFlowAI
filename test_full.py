"""Full functional test of all InfoFlow AI features."""
import urllib.request
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://localhost:9000"
passed = 0
failed = 0

def post(path, data):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    r = urllib.request.urlopen(req)
    return json.loads(r.read())

def get(path):
    r = urllib.request.urlopen(BASE + path)
    return json.loads(r.read())

def delete(path):
    req = urllib.request.Request(BASE + path, method="DELETE")
    r = urllib.request.urlopen(req)
    return json.loads(r.read())

def test(name, fn):
    global passed, failed
    try:
        result = fn()
        passed += 1
        print(f"  PASS  {name}")
        return result
    except Exception as e:
        failed += 1
        print(f"  FAIL  {name} -> {e}")
        return None

print("=" * 60)
print("  InfoFlow AI — Full Feature Test")
print("=" * 60)

# --- 1. Chat ---
print("\n--- Chat ---")
r = test("Basic chat query", lambda: post("/api/chat", {"query": "What is the leave policy?"}))
if r:
    assert len(r["answer"]) > 10, "Answer too short"
    assert r["chunks_retrieved"] > 0, "No chunks retrieved"
    print(f"         answer={len(r['answer'])} chars, sources={len(r['sources'])}, time={r['response_time']}s")

# --- 2. Chat with category filter ---
r = test("Chat with category filter", lambda: post("/api/chat", {"query": "password reset", "category": "IT Support"}))
if r:
    print(f"         answer={len(r['answer'])} chars, sources={len(r['sources'])}")
    for s in r.get("sources", []):
        print(f"           - {s['filename']} ({s['category']}, {s['relevance']}%)")

# --- 3. Multi-turn conversation ---
history = [
    {"role": "user", "content": "What is the leave policy?"},
    {"role": "assistant", "content": "The leave policy includes annual and sick leave."},
]
r = test("Multi-turn conversation", lambda: post("/api/chat", {
    "query": "How many days of sick leave?",
    "conversation_history": history,
}))
if r:
    print(f"         answer={len(r['answer'])} chars, sources={len(r['sources'])}")

# --- 4. Chat with non-existent category ---
r = test("Chat with non-existent category", lambda: post("/api/chat", {
    "query": "What is the leave policy?",
    "category": "Nonexistent Category",
}))
if r:
    print(f"         answer: {r['answer'][:80]}")

# --- 5. Empty query (should fail 400) ---
def test_empty_query():
    try:
        post("/api/chat", {"query": ""})
        raise AssertionError("Should have returned 400")
    except urllib.error.HTTPError as e:
        assert e.code == 400, f"Expected 400, got {e.code}"
        return {"status": e.code}

test("Empty query rejected (400)", test_empty_query)

# --- 6. Whitespace-only query (should fail 400) ---
def test_whitespace_query():
    try:
        post("/api/chat", {"query": "   "})
        raise AssertionError("Should have returned 400")
    except urllib.error.HTTPError as e:
        assert e.code == 400, f"Expected 400, got {e.code}"
        return {"status": e.code}

test("Whitespace query rejected (400)", test_whitespace_query)

# --- Feedback ---
print("\n--- Feedback ---")
test("Thumbs up feedback", lambda: post("/api/feedback", {"query": "leave policy", "rating": "up"}))
test("Thumbs down + comment", lambda: post("/api/feedback", {"query": "test", "rating": "down", "comment": "Not relevant"}))

# --- Conversations ---
print("\n--- Conversations ---")
test("Save conversation", lambda: post("/api/conversations", {
    "session_id": "func-test-001",
    "messages": [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi! How can I help?"},
        {"role": "user", "content": "What is onboarding?"},
        {"role": "assistant", "content": "Onboarding is..."},
    ],
}))

r = test("List conversations", lambda: get("/api/conversations"))
if r:
    convos = r.get("conversations", [])
    print(f"         {len(convos)} conversation(s)")
    found = any(c["session_id"] == "func-test-001" for c in convos)
    print(f"         test conversation found: {found}")

r = test("Get specific conversation", lambda: get("/api/conversations/func-test-001"))
if r:
    print(f"         messages: {len(r.get('messages', []))}")

# Delete test conversation
test("Delete conversation", lambda: delete("/api/conversations/func-test-001"))

# Non-existent conversation
def test_missing_convo():
    try:
        get("/api/conversations/does-not-exist")
        raise AssertionError("Should have returned 404")
    except urllib.error.HTTPError as e:
        assert e.code == 404, f"Expected 404, got {e.code}"
        return {"status": e.code}

test("Get missing conversation (404)", test_missing_convo)

# --- Documents ---
print("\n--- Documents ---")
r = test("List documents", lambda: get("/api/documents"))
if r:
    docs = r.get("documents", [])
    print(f"         {len(docs)} documents")
    for d in docs[:3]:
        print(f"           - {d['filename']} ({d['category']}, {d['chunk_count']} chunks)")

# Delete non-existent doc
def test_missing_doc():
    try:
        delete("/api/documents/nonexistent123")
        raise AssertionError("Should have returned 404")
    except urllib.error.HTTPError as e:
        assert e.code == 404, f"Expected 404, got {e.code}"
        return {"status": e.code}

test("Delete missing document (404)", test_missing_doc)

# --- Categories & Stats ---
print("\n--- Categories & Stats ---")
r = test("Get categories", lambda: get("/api/categories"))
if r:
    cats = r.get("categories", [])
    print(f"         {len(cats)} categories: {', '.join(cats[:5])}...")

r = test("Get stats", lambda: get("/api/stats"))
if r:
    print(f"         docs={r['total_documents']}, chunks={r['total_chunks']}, cats={r['categories']}")

# --- Analytics ---
print("\n--- Analytics ---")
r = test("Get analytics", lambda: get("/api/analytics"))
if r:
    print(f"         queries={r['total_queries']}, avg_time={r['avg_response_time']}s")
    fb = r.get("feedback_summary", {})
    print(f"         feedback: {fb.get('positive', 0)} positive, {fb.get('negative', 0)} negative")

# --- Health ---
print("\n--- Health ---")
r = test("Health check", lambda: get("/api/health"))
if r:
    print(f"         status={r['status']}, provider={r['llm_provider']}, key={r['api_key_configured']}")

# --- Frontend HTML ---
print("\n--- Frontend ---")
def check_html(path):
    r = urllib.request.urlopen(BASE + path)
    content = r.read().decode("utf-8")
    assert r.status == 200
    assert "<html" in content.lower(), "Not valid HTML"
    return {"status": r.status, "size": len(content)}

r = test("Index page (HTML)", lambda: check_html("/"))
if r:
    print(f"         size={r['size']} bytes")

r = test("Analytics page (HTML)", lambda: check_html("/analytics"))
if r:
    print(f"         size={r['size']} bytes")

# --- Summary ---
print("\n" + "=" * 60)
total = passed + failed
print(f"  RESULTS: {passed} passed, {failed} failed, {total} total")
if failed == 0:
    print("  ALL TESTS PASSED!")
else:
    print(f"  {failed} TEST(S) FAILED")
print("=" * 60)
