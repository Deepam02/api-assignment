#!/usr/bin/env python3
"""
Notes API Test Suite
Simulates automated evaluation of all endpoints.
Usage: python test_notes_api.py [base_url]
Default base URL: http://127.0.0.1:8001
"""

import sys
import json
import uuid
import requests
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
BASE_URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8001"

# Test users (random suffix so reruns don't collide on unique email constraint)
SUFFIX = uuid.uuid4().hex[:6]
USER_A = {"email": f"user_a_{SUFFIX}@test.com", "password": "SecurePass123!"}
USER_B = {"email": f"user_b_{SUFFIX}@test.com", "password": "SecurePass456!"}

# ── State shared across tests ─────────────────────────────────────────────────
state = {
    "token_a": None,
    "token_b": None,
    "note_id": None,
    "shared_note_id": None,
}

# ── Helpers ───────────────────────────────────────────────────────────────────
PASS  = "\033[92m✓\033[0m"
FAIL  = "\033[91m✗\033[0m"
SKIP  = "\033[93m~\033[0m"
BOLD  = "\033[1m"
RESET = "\033[0m"
DIM   = "\033[2m"

results = []

def check(name, passed, expected=None, got=None, critical=False):
    status = PASS if passed else FAIL
    results.append((name, passed, critical))
    tag = f"{BOLD}[CRITICAL]{RESET} " if critical else ""
    print(f"  {status} {tag}{name}")
    if not passed and (expected is not None or got is not None):
        print(f"     {DIM}expected: {expected}{RESET}")
        print(f"     {DIM}got:      {got}{RESET}")
    return passed


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def section(title):
    print(f"\n{BOLD}{'─' * 60}{RESET}")
    print(f"{BOLD}  {title}{RESET}")
    print(f"{BOLD}{'─' * 60}{RESET}")


def is_valid_uuid(val):
    try:
        uuid.UUID(str(val))
        return True
    except (ValueError, AttributeError):
        return False


def is_valid_datetime(val):
    if val is None:
        return False
    try:
        datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def valid_note_shape(note):
    required = {"id", "title", "content", "created_at", "updated_at"}
    if not required.issubset(note.keys()):
        return False, f"missing keys: {required - note.keys()}"
    if not is_valid_uuid(note["id"]):
        return False, f"id is not a valid UUID: {note['id']}"
    if not is_valid_datetime(note["created_at"]):
        return False, f"created_at is not a valid datetime: {note['created_at']}"
    if not is_valid_datetime(note["updated_at"]):
        return False, f"updated_at is not a valid datetime: {note['updated_at']}"
    return True, None


# ══════════════════════════════════════════════════════════════════════════════
# 1. /about
# ══════════════════════════════════════════════════════════════════════════════
section("1. GET /about")
try:
    r = requests.get(f"{BASE_URL}/about", timeout=10)
    check("Status 200", r.status_code == 200,
          expected=200, got=r.status_code, critical=True)
    body = r.json()
    check("Has 'name' field", "name" in body, got=list(body.keys()))
    check("Has 'email' field", "email" in body, got=list(body.keys()))
    check("Has 'my features' key (with space)", "my features" in body,
          expected="'my features'", got=list(body.keys()), critical=True)
    check("'my features' is a dict", isinstance(body.get("my features"), dict))
    check("Content-Type is application/json",
          "application/json" in r.headers.get("content-type", ""))
except Exception as e:
    check("Request succeeded", False, got=str(e), critical=True)


# ══════════════════════════════════════════════════════════════════════════════
# 2. /openapi.json
# ══════════════════════════════════════════════════════════════════════════════
section("2. GET /openapi.json")
try:
    r = requests.get(f"{BASE_URL}/openapi.json", timeout=10)
    check("Status 200", r.status_code == 200,
          expected=200, got=r.status_code, critical=True)
    check("No auth required", r.status_code != 401,
          expected="no 401", got=r.status_code)
    body = r.json()
    check("Has 'openapi' version field", "openapi" in body)
    check("Has 'paths' field", "paths" in body)
    check("Has 'info' field", "info" in body)
except Exception as e:
    check("Request succeeded", False, got=str(e), critical=True)


# ══════════════════════════════════════════════════════════════════════════════
# 3. POST /register
# ══════════════════════════════════════════════════════════════════════════════
section("3. POST /register")

# Register User A
try:
    r = requests.post(f"{BASE_URL}/register", json=USER_A, timeout=10)
    check("User A: Status 201", r.status_code == 201,
          expected=201, got=r.status_code, critical=True)
    body = r.json()
    check("User A: Has 'message' field", "message" in body, got=list(body.keys()))
except Exception as e:
    check("User A: Request succeeded", False, got=str(e), critical=True)

# Register User B
try:
    r = requests.post(f"{BASE_URL}/register", json=USER_B, timeout=10)
    check("User B: Status 201", r.status_code == 201,
          expected=201, got=r.status_code, critical=True)
except Exception as e:
    check("User B: Request succeeded", False, got=str(e), critical=True)

# Duplicate email
try:
    r = requests.post(f"{BASE_URL}/register", json=USER_A, timeout=10)
    check("Duplicate email: Status 409", r.status_code == 409,
          expected=409, got=r.status_code)
except Exception as e:
    check("Duplicate email: Request succeeded", False, got=str(e))

# Invalid email format
try:
    r = requests.post(f"{BASE_URL}/register",
                      json={"email": "not-an-email", "password": "pass123"},
                      timeout=10)
    check("Invalid email format: Status 422", r.status_code == 422,
          expected=422, got=r.status_code)
except Exception as e:
    check("Invalid email format: Request succeeded", False, got=str(e))

# Missing password
try:
    r = requests.post(f"{BASE_URL}/register",
                      json={"email": f"nopw_{SUFFIX}@test.com"},
                      timeout=10)
    check("Missing password: Status 422", r.status_code == 422,
          expected=422, got=r.status_code)
except Exception as e:
    check("Missing password: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 4. POST /login
# ══════════════════════════════════════════════════════════════════════════════
section("4. POST /login")

# Valid login User A
try:
    r = requests.post(f"{BASE_URL}/login", json=USER_A, timeout=10)
    check("User A: Status 200", r.status_code == 200,
          expected=200, got=r.status_code, critical=True)
    body = r.json()
    check("User A: Has 'access_token'", "access_token" in body,
          got=list(body.keys()), critical=True)
    check("User A: Only 'access_token' key (strict schema)",
          set(body.keys()) == {"access_token"}, got=list(body.keys()))
    state["token_a"] = body.get("access_token")
except Exception as e:
    check("User A: Request succeeded", False, got=str(e), critical=True)

# Valid login User B
try:
    r = requests.post(f"{BASE_URL}/login", json=USER_B, timeout=10)
    check("User B: Status 200", r.status_code == 200,
          expected=200, got=r.status_code, critical=True)
    state["token_b"] = r.json().get("access_token")
except Exception as e:
    check("User B: Request succeeded", False, got=str(e), critical=True)

# Wrong password
try:
    r = requests.post(f"{BASE_URL}/login",
                      json={"email": USER_A["email"], "password": "wrongpassword"},
                      timeout=10)
    check("Wrong password: Status 401", r.status_code == 401,
          expected=401, got=r.status_code, critical=True)
    body = r.json()
    check("Wrong password: message = 'Invalid email or password'",
          body.get("message") == "Invalid email or password",
          expected="Invalid email or password", got=body.get("message"), critical=True)
except Exception as e:
    check("Wrong password: Request succeeded", False, got=str(e), critical=True)

# Nonexistent email
try:
    r = requests.post(f"{BASE_URL}/login",
                      json={"email": "ghost@nowhere.com", "password": "whatever"},
                      timeout=10)
    check("Nonexistent email: Status 401", r.status_code == 401,
          expected=401, got=r.status_code)
    body = r.json()
    check("Nonexistent email: Same message (no field leak)",
          body.get("message") == "Invalid email or password",
          expected="Invalid email or password", got=body.get("message"))
except Exception as e:
    check("Nonexistent email: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 5. POST /notes  (create)
# ══════════════════════════════════════════════════════════════════════════════
section("5. POST /notes")

if not state["token_a"]:
    print(f"  {SKIP} Skipping — no token for User A")
else:
    # Create note
    try:
        r = requests.post(f"{BASE_URL}/notes",
                          json={"title": "My First Note", "content": "Hello World"},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Status 201", r.status_code == 201,
              expected=201, got=r.status_code, critical=True)
        note = r.json()
        ok, err = valid_note_shape(note)
        check("Valid NoteOut shape", ok, got=err)
        check("Title matches", note.get("title") == "My First Note",
              expected="My First Note", got=note.get("title"))
        check("Content matches", note.get("content") == "Hello World",
              expected="Hello World", got=note.get("content"))
        state["note_id"] = note.get("id")
    except Exception as e:
        check("Request succeeded", False, got=str(e), critical=True)

    # Create second note for list/search tests
    try:
        r = requests.post(f"{BASE_URL}/notes",
                          json={"title": "Searchable Note", "content": "findme unique content xyz"},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Second note: Status 201", r.status_code == 201,
              expected=201, got=r.status_code)
    except Exception as e:
        check("Second note: Request succeeded", False, got=str(e))

    # No auth
    try:
        r = requests.post(f"{BASE_URL}/notes",
                          json={"title": "x", "content": "y"},
                          timeout=10)
        check("No auth: Status 401/403", r.status_code in (401, 403),
              expected="401 or 403", got=r.status_code)
    except Exception as e:
        check("No auth: Request succeeded", False, got=str(e))

    # Missing title
    try:
        r = requests.post(f"{BASE_URL}/notes",
                          json={"content": "no title here"},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Missing title: Status 422", r.status_code == 422,
              expected=422, got=r.status_code)
    except Exception as e:
        check("Missing title: Request succeeded", False, got=str(e))

    # Missing content
    try:
        r = requests.post(f"{BASE_URL}/notes",
                          json={"title": "no content"},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Missing content: Status 422", r.status_code == 422,
              expected=422, got=r.status_code)
    except Exception as e:
        check("Missing content: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 6. GET /notes  (list)
# ══════════════════════════════════════════════════════════════════════════════
section("6. GET /notes")

if not state["token_a"]:
    print(f"  {SKIP} Skipping — no token for User A")
else:
    try:
        r = requests.get(f"{BASE_URL}/notes",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Status 200", r.status_code == 200,
              expected=200, got=r.status_code, critical=True)
        notes = r.json()
        check("Returns a list", isinstance(notes, list),
              expected="list", got=type(notes).__name__)
        check("At least 1 note returned", len(notes) >= 1, got=len(notes))
        if notes:
            ok, err = valid_note_shape(notes[0])
            check("First item has valid NoteOut shape", ok, got=err)
    except Exception as e:
        check("Request succeeded", False, got=str(e), critical=True)

    # No auth
    try:
        r = requests.get(f"{BASE_URL}/notes", timeout=10)
        check("No auth: Status 401/403", r.status_code in (401, 403),
              expected="401 or 403", got=r.status_code)
    except Exception as e:
        check("No auth: Request succeeded", False, got=str(e))

    # Pagination
    try:
        r = requests.get(f"{BASE_URL}/notes?skip=0&limit=1",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Pagination skip=0&limit=1: Status 200", r.status_code == 200,
              expected=200, got=r.status_code)
        notes = r.json()
        check("Pagination limit respected", len(notes) <= 1, got=len(notes))
    except Exception as e:
        check("Pagination: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 7. GET /notes/{id}  (get single)
# ══════════════════════════════════════════════════════════════════════════════
section("7. GET /notes/{id}")

if not state["token_a"] or not state["note_id"]:
    print(f"  {SKIP} Skipping — missing token or note_id")
else:
    # Owner can access
    try:
        r = requests.get(f"{BASE_URL}/notes/{state['note_id']}",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Owner access: Status 200", r.status_code == 200,
              expected=200, got=r.status_code, critical=True)
        note = r.json()
        ok, err = valid_note_shape(note)
        check("Owner access: Valid NoteOut shape", ok, got=err)
        check("Owner access: Correct note returned",
              note.get("id") == state["note_id"],
              expected=state["note_id"], got=note.get("id"))
    except Exception as e:
        check("Owner access: Request succeeded", False, got=str(e), critical=True)

    # Non-owner (User B) cannot access before sharing
    if state["token_b"]:
        try:
            r = requests.get(f"{BASE_URL}/notes/{state['note_id']}",
                             headers=auth_headers(state["token_b"]),
                             timeout=10)
            check("Non-owner before share: Status 403/404",
                  r.status_code in (403, 404),
                  expected="403 or 404", got=r.status_code, critical=True)
        except Exception as e:
            check("Non-owner before share: Request succeeded", False, got=str(e), critical=True)

    # Nonexistent note ID
    try:
        fake_id = str(uuid.uuid4())
        r = requests.get(f"{BASE_URL}/notes/{fake_id}",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Nonexistent ID: Status 404", r.status_code == 404,
              expected=404, got=r.status_code)
    except Exception as e:
        check("Nonexistent ID: Request succeeded", False, got=str(e))

    # No auth
    try:
        r = requests.get(f"{BASE_URL}/notes/{state['note_id']}", timeout=10)
        check("No auth: Status 401/403", r.status_code in (401, 403),
              expected="401 or 403", got=r.status_code)
    except Exception as e:
        check("No auth: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 8. PUT /notes/{id}  (update)
# ══════════════════════════════════════════════════════════════════════════════
section("8. PUT /notes/{id}")

if not state["token_a"] or not state["note_id"]:
    print(f"  {SKIP} Skipping — missing token or note_id")
else:
    # Owner can update
    try:
        r = requests.put(f"{BASE_URL}/notes/{state['note_id']}",
                         json={"title": "Updated Title", "content": "Updated Content"},
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Owner update: Status 200", r.status_code == 200,
              expected=200, got=r.status_code, critical=True)
        note = r.json()
        ok, err = valid_note_shape(note)
        check("Owner update: Valid NoteOut shape", ok, got=err)
        check("Owner update: Title updated",
              note.get("title") == "Updated Title",
              expected="Updated Title", got=note.get("title"))
        check("Owner update: updated_at changed or present",
              note.get("updated_at") is not None)
    except Exception as e:
        check("Owner update: Request succeeded", False, got=str(e), critical=True)

    # Non-owner cannot update
    if state["token_b"]:
        try:
            r = requests.put(f"{BASE_URL}/notes/{state['note_id']}",
                             json={"title": "Hacked", "content": "Hacked"},
                             headers=auth_headers(state["token_b"]),
                             timeout=10)
            check("Non-owner update: Status 403/404",
                  r.status_code in (403, 404),
                  expected="403 or 404", got=r.status_code)
        except Exception as e:
            check("Non-owner update: Request succeeded", False, got=str(e))

    # Nonexistent note
    try:
        fake_id = str(uuid.uuid4())
        r = requests.put(f"{BASE_URL}/notes/{fake_id}",
                         json={"title": "x", "content": "y"},
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Nonexistent ID: Status 404", r.status_code == 404,
              expected=404, got=r.status_code)
    except Exception as e:
        check("Nonexistent ID: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 9. POST /notes/{id}/share
# ══════════════════════════════════════════════════════════════════════════════
section("9. POST /notes/{id}/share")

if not state["token_a"] or not state["note_id"] or not state["token_b"]:
    print(f"  {SKIP} Skipping — missing tokens or note_id")
else:
    # Owner shares with User B
    try:
        r = requests.post(f"{BASE_URL}/notes/{state['note_id']}/share",
                          json={"share_with_email": USER_B["email"]},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Share with User B: Status 200", r.status_code == 200,
              expected=200, got=r.status_code, critical=True)
        body = r.json()
        check("Share response: Has 'message' field",
              "message" in body, got=list(body.keys()))
    except Exception as e:
        check("Share with User B: Request succeeded", False, got=str(e), critical=True)

    # After sharing, User B can access the note
    try:
        r = requests.get(f"{BASE_URL}/notes/{state['note_id']}",
                         headers=auth_headers(state["token_b"]),
                         timeout=10)
        check("Shared user (B) can GET note: Status 200",
              r.status_code == 200,
              expected=200, got=r.status_code, critical=True)
    except Exception as e:
        check("Shared user access: Request succeeded", False, got=str(e), critical=True)

    # Sharing again (duplicate) returns 409
    try:
        r = requests.post(f"{BASE_URL}/notes/{state['note_id']}/share",
                          json={"share_with_email": USER_B["email"]},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Duplicate share: Status 409", r.status_code == 409,
              expected=409, got=r.status_code)
    except Exception as e:
        check("Duplicate share: Request succeeded", False, got=str(e))

    # Share with self
    try:
        r = requests.post(f"{BASE_URL}/notes/{state['note_id']}/share",
                          json={"share_with_email": USER_A["email"]},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Share with self: Status 400", r.status_code == 400,
              expected=400, got=r.status_code)
    except Exception as e:
        check("Share with self: Request succeeded", False, got=str(e))

    # Share with nonexistent email
    try:
        r = requests.post(f"{BASE_URL}/notes/{state['note_id']}/share",
                          json={"share_with_email": "ghost@nowhere.com"},
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Share with nonexistent email: Status 404",
              r.status_code == 404,
              expected=404, got=r.status_code)
    except Exception as e:
        check("Share with nonexistent email: Request succeeded", False, got=str(e))

    # Non-owner tries to share
    try:
        r = requests.post(f"{BASE_URL}/notes/{state['note_id']}/share",
                          json={"share_with_email": USER_A["email"]},
                          headers=auth_headers(state["token_b"]),
                          timeout=10)
        check("Non-owner share attempt: Status 403",
              r.status_code == 403,
              expected=403, got=r.status_code)
    except Exception as e:
        check("Non-owner share attempt: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 10. Note Version History (custom feature)
# ══════════════════════════════════════════════════════════════════════════════
section("10. GET /notes/{id}/history  &  POST /notes/{id}/restore/{version_num}")

if not state["token_a"] or not state["note_id"]:
    print(f"  {SKIP} Skipping — missing token or note_id")
else:
    # History should exist (we did one PUT earlier)
    try:
        r = requests.get(f"{BASE_URL}/notes/{state['note_id']}/history",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("GET history: Status 200", r.status_code == 200,
              expected=200, got=r.status_code)
        versions = r.json()
        check("GET history: Returns a list", isinstance(versions, list),
              expected="list", got=type(versions).__name__)
        check("GET history: At least 1 version exists", len(versions) >= 1,
              got=len(versions))
        if versions:
            v = versions[0]
            check("Version shape has required fields",
                  all(k in v for k in ("id", "version_num", "title", "content", "saved_at")),
                  got=list(v.keys()))
            first_version_num = versions[-1].get("version_num")  # oldest version

            # Restore that version
            try:
                r2 = requests.post(
                    f"{BASE_URL}/notes/{state['note_id']}/restore/{first_version_num}",
                    headers=auth_headers(state["token_a"]),
                    timeout=10)
                check("POST restore: Status 200", r2.status_code == 200,
                      expected=200, got=r2.status_code)
                restored = r2.json()
                ok, err = valid_note_shape(restored)
                check("POST restore: Returns valid NoteOut", ok, got=err)
            except Exception as e:
                check("POST restore: Request succeeded", False, got=str(e))
    except Exception as e:
        check("GET history: Request succeeded", False, got=str(e))

    # Nonexistent version
    try:
        r = requests.post(f"{BASE_URL}/notes/{state['note_id']}/restore/9999",
                          headers=auth_headers(state["token_a"]),
                          timeout=10)
        check("Restore nonexistent version: Status 404", r.status_code == 404,
              expected=404, got=r.status_code)
    except Exception as e:
        check("Restore nonexistent version: Request succeeded", False, got=str(e))

    # Non-owner cannot view history
    if state["token_b"]:
        try:
            r = requests.get(f"{BASE_URL}/notes/{state['note_id']}/history",
                             headers=auth_headers(state["token_b"]),
                             timeout=10)
            check("Non-owner history: Status 403", r.status_code == 403,
                  expected=403, got=r.status_code)
        except Exception as e:
            check("Non-owner history: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 11. GET /search
# ══════════════════════════════════════════════════════════════════════════════
section("11. GET /search?q=keyword")

if not state["token_a"]:
    print(f"  {SKIP} Skipping — no token for User A")
else:
    # Search for a known term
    try:
        r = requests.get(f"{BASE_URL}/search?q=findme",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Status 200", r.status_code == 200,
              expected=200, got=r.status_code)
        results_list = r.json()
        check("Returns a list", isinstance(results_list, list),
              expected="list", got=type(results_list).__name__)
        check("Found at least 1 result for 'findme'", len(results_list) >= 1,
              got=len(results_list))
        if results_list:
            ok, err = valid_note_shape(results_list[0])
            check("Result has valid NoteOut shape", ok, got=err)
    except Exception as e:
        check("Search 'findme': Request succeeded", False, got=str(e))

    # Search with no results
    try:
        r = requests.get(f"{BASE_URL}/search?q=zzznoresultszzz",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("No-match search: Status 200", r.status_code == 200,
              expected=200, got=r.status_code)
        check("No-match search: Returns empty list", r.json() == [],
              expected=[], got=r.json())
    except Exception as e:
        check("No-match search: Request succeeded", False, got=str(e))

    # Missing q param
    try:
        r = requests.get(f"{BASE_URL}/search",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("Missing q: Status 422", r.status_code == 422,
              expected=422, got=r.status_code)
    except Exception as e:
        check("Missing q: Request succeeded", False, got=str(e))

    # No auth
    try:
        r = requests.get(f"{BASE_URL}/search?q=test", timeout=10)
        check("No auth: Status 401/403", r.status_code in (401, 403),
              expected="401 or 403", got=r.status_code)
    except Exception as e:
        check("No auth: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# 12. DELETE /notes/{id}
# ══════════════════════════════════════════════════════════════════════════════
section("12. DELETE /notes/{id}")

if not state["token_a"] or not state["note_id"]:
    print(f"  {SKIP} Skipping — missing token or note_id")
else:
    # Non-owner cannot delete
    if state["token_b"]:
        try:
            r = requests.delete(f"{BASE_URL}/notes/{state['note_id']}",
                                headers=auth_headers(state["token_b"]),
                                timeout=10)
            check("Non-owner delete: Status 403", r.status_code == 403,
                  expected=403, got=r.status_code, critical=True)
        except Exception as e:
            check("Non-owner delete: Request succeeded", False, got=str(e), critical=True)

    # Owner can delete
    try:
        r = requests.delete(f"{BASE_URL}/notes/{state['note_id']}",
                            headers=auth_headers(state["token_a"]),
                            timeout=10)
        check("Owner delete: Status 204", r.status_code == 204,
              expected=204, got=r.status_code, critical=True)
        check("Owner delete: Empty body", len(r.content) == 0,
              expected="empty body", got=f"{len(r.content)} bytes")
    except Exception as e:
        check("Owner delete: Request succeeded", False, got=str(e), critical=True)

    # Deleted note is now gone
    try:
        r = requests.get(f"{BASE_URL}/notes/{state['note_id']}",
                         headers=auth_headers(state["token_a"]),
                         timeout=10)
        check("After delete: GET returns 404", r.status_code == 404,
              expected=404, got=r.status_code)
    except Exception as e:
        check("After delete: Request succeeded", False, got=str(e))

    # Delete nonexistent
    try:
        fake_id = str(uuid.uuid4())
        r = requests.delete(f"{BASE_URL}/notes/{fake_id}",
                            headers=auth_headers(state["token_a"]),
                            timeout=10)
        check("Delete nonexistent: Status 404", r.status_code == 404,
              expected=404, got=r.status_code)
    except Exception as e:
        check("Delete nonexistent: Request succeeded", False, got=str(e))


# ══════════════════════════════════════════════════════════════════════════════
# Summary
# ══════════════════════════════════════════════════════════════════════════════
print(f"\n{BOLD}{'═' * 60}{RESET}")
print(f"{BOLD}  RESULTS{RESET}")
print(f"{BOLD}{'═' * 60}{RESET}")

total   = len(results)
passed  = sum(1 for _, p, _ in results if p)
failed  = total - passed
critical_failures = [(n, p, c) for n, p, c in results if not p and c]

print(f"\n  Total:   {total}")
print(f"  {PASS} Passed: {passed}")
print(f"  {FAIL} Failed: {failed}")

if critical_failures:
    print(f"\n  {BOLD}Critical failures:{RESET}")
    for name, _, _ in critical_failures:
        print(f"    {FAIL} {name}")

score = int((passed / total) * 100) if total else 0
bar_filled = score // 5
bar = "█" * bar_filled + "░" * (20 - bar_filled)
color = "\033[92m" if score >= 80 else "\033[93m" if score >= 60 else "\033[91m"
print(f"\n  Score: {color}{bar} {score}%{RESET}\n")