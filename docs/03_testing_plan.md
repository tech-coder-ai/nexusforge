# NexusForge — Testing Plan
### Version 1.0 | June 2026

---

## 1. Testing Strategy Overview

NexusForge uses a **testing pyramid** approach:

```
         /\
        /E2E\           <- Playwright (10%)
       /──────\
      / Integ. \        <- pytest + httpx (30%)
     /──────────\
    /  Unit Tests \     <- pytest + vitest (60%)
   /──────────────\
```

---

## 2. Backend Testing (Python / pytest)

### 2.1 Unit Tests

#### Auth Service Tests
```python
# tests/unit/test_auth_service.py

def test_password_hashing():
    """BCrypt hash is non-deterministic but verifiable"""
    hash1 = auth_service.hash_password("secret123")
    assert auth_service.verify_password("secret123", hash1) is True
    assert auth_service.verify_password("wrong", hash1) is False

def test_jwt_token_creation_and_decode():
    token = auth_service.create_access_token({"sub": "user-uuid"})
    payload = auth_service.decode_token(token)
    assert payload["sub"] == "user-uuid"

def test_jwt_token_expiry():
    token = auth_service.create_access_token(
        {"sub": "user-uuid"}, 
        expires_delta=timedelta(seconds=-1)  # already expired
    )
    with pytest.raises(TokenExpiredError):
        auth_service.decode_token(token)
```

#### Encryption Service Tests
```python
# tests/unit/test_encryption.py

def test_encrypt_decrypt_roundtrip():
    service = EncryptionService("test-secret-key-32-bytes-long!!!")
    original = "sk-proj-abc123"
    encrypted = service.encrypt(original)
    assert encrypted != original
    assert service.decrypt(encrypted) == original

def test_encrypted_value_is_not_plaintext():
    service = EncryptionService("test-secret-key")
    assert "sk-proj" not in service.encrypt("sk-proj-abc123")
```

#### Capability Registry Tests
```python
# tests/unit/test_capability_registry.py

def test_load_valid_manifest(tmp_path):
    manifest_content = """
    id: test-cap
    name: Test Capability
    tools:
      - id: test_tool
        name: Test Tool
        schema: {}
    """
    (tmp_path / "capability.yaml").write_text(manifest_content)
    registry = CapabilityRegistry(str(tmp_path))
    caps = registry.load_all()
    assert "test-cap" in caps

def test_invalid_manifest_is_skipped(tmp_path, caplog):
    (tmp_path / "bad.yaml").write_text("invalid: {yaml: [}")
    registry = CapabilityRegistry(str(tmp_path))
    caps = registry.load_all()
    assert len(caps) == 0
    assert "Failed to load" in caplog.text

def test_disabled_capability_tools_not_registered():
    registry = CapabilityRegistry()
    registry.set_enabled("web-research", False)
    tools = registry.get_all_tools()
    tool_ids = [t.id for t in tools]
    assert "web_search" not in tool_ids
```

#### File Service Tests
```python
# tests/unit/test_file_service.py

def test_path_traversal_blocked(tmp_path):
    service = FileService(workspace_root=str(tmp_path))
    with pytest.raises(PermissionError):
        service.validate_path(str(tmp_path) + "/../etc/passwd")

def test_read_file_within_workspace(tmp_path):
    (tmp_path / "test.py").write_text("print('hello')")
    service = FileService(workspace_root=str(tmp_path))
    content = service.read_file("test.py")
    assert content == "print('hello')"

def test_write_file_creates_directories(tmp_path):
    service = FileService(workspace_root=str(tmp_path))
    service.write_file("nested/dir/file.py", "# new file")
    assert (tmp_path / "nested/dir/file.py").exists()
```

#### Agent Orchestrator Tests
```python
# tests/unit/test_agent_orchestrator.py

@pytest.mark.asyncio
async def test_orchestrator_sends_text_delta(mock_llm, mock_ws):
    """Text delta events are forwarded to WebSocket"""
    mock_llm.stream.return_value = [
        TextDelta("Hello "), TextDelta("world")
    ]
    orchestrator = AgentOrchestrator(llm=mock_llm, ws=mock_ws)
    await orchestrator.run("Say hello")
    assert mock_ws.send.call_count == 2

@pytest.mark.asyncio
async def test_orchestrator_dispatches_tool_call(mock_llm, mock_tool_executor):
    """Tool calls are dispatched to ToolExecutor"""
    mock_llm.stream.return_value = [
        ToolUse(id="1", name="read_file", input={"path": "app.py"})
    ]
    orchestrator = AgentOrchestrator(llm=mock_llm, executor=mock_tool_executor)
    await orchestrator.run("Read app.py")
    mock_tool_executor.execute.assert_called_once_with("read_file", {"path": "app.py"})

@pytest.mark.asyncio
async def test_orchestrator_requests_approval_for_dangerous_command():
    """Shell commands matching dangerous patterns require approval"""
    # Test that rm -rf triggers approval_required event
```

### 2.2 Integration Tests

```python
# tests/integration/test_sessions_api.py

@pytest.mark.asyncio
async def test_create_session(client: AsyncClient, auth_headers):
    response = await client.post(
        "/api/sessions",
        json={"title": "Test Session", "working_directory": "/tmp"},
        headers=auth_headers
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Test Session"
    assert "id" in data

@pytest.mark.asyncio
async def test_session_not_accessible_by_other_user(client, auth_headers, other_auth_headers):
    create = await client.post("/api/sessions", json={"title": "Private"}, headers=auth_headers)
    session_id = create.json()["id"]
    response = await client.get(f"/api/sessions/{session_id}", headers=other_auth_headers)
    assert response.status_code == 403

@pytest.mark.asyncio
async def test_list_sessions_pagination(client, auth_headers):
    for i in range(15):
        await client.post("/api/sessions", json={"title": f"S{i}"}, headers=auth_headers)
    response = await client.get("/api/sessions?page=1&limit=10", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 10
    assert data["total"] == 15

@pytest.mark.asyncio
async def test_provider_api_key_not_returned(client, admin_headers):
    await client.post(
        "/api/providers",
        json={"name": "OpenAI", "provider_type": "openai", "api_key": "sk-test-key"},
        headers=admin_headers
    )
    response = await client.get("/api/providers", headers=admin_headers)
    for provider in response.json():
        assert "sk-test-key" not in str(provider)
        assert provider.get("api_key_encrypted") is None
```

### 2.3 WebSocket Tests

```python
# tests/integration/test_websocket.py

@pytest.mark.asyncio
async def test_websocket_streaming(app, auth_token):
    async with websockets.connect(
        f"ws://localhost:8000/ws/sessions/{SESSION_ID}?token={auth_token}"
    ) as ws:
        await ws.send(json.dumps({
            "type": "user_message",
            "content": "Say exactly: hello"
        }))
        events = []
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
            events.append(msg)
            if msg["type"] == "message_complete":
                break
        
        event_types = [e["type"] for e in events]
        assert "text_delta" in event_types
        assert "message_complete" in event_types
```

---

## 3. Frontend Testing (Angular / Vitest + Cypress)

### 3.1 Unit Tests (Vitest / Jasmine)

#### ChatService Tests
```typescript
// src/app/features/sessions/services/chat.service.spec.ts

describe('ChatService', () => {
  it('should buffer streaming deltas and emit complete messages', () => {
    const service = TestBed.inject(ChatService);
    const chunks = ['Hello ', 'world', '!'];
    const result: string[] = [];
    
    service.streamBuffer$.subscribe(msg => result.push(msg));
    chunks.forEach(c => service.onDelta(c));
    service.onComplete();
    
    expect(result.join('')).toBe('Hello world!');
  });

  it('should parse tool call events into ToolCallState', () => {
    const service = TestBed.inject(ChatService);
    service.onEvent({ type: 'tool_call_start', tool_id: 'read_file', input: { path: 'app.py' } });
    
    const calls = service.activeCalls$.getValue();
    expect(calls[0].status).toBe('running');
    expect(calls[0].toolId).toBe('read_file');
  });
});
```

#### SessionStore Tests (NgRx)
```typescript
describe('SessionStore', () => {
  it('should add session to list on createSession success', () => {
    const session = { id: '1', title: 'New' };
    store.dispatch(SessionActions.createSessionSuccess({ session }));
    
    const sessions = store.selectSignal(selectAllSessions)();
    expect(sessions).toContainEqual(session);
  });

  it('should mark session as archived', () => {
    store.dispatch(SessionActions.archiveSessionSuccess({ id: '1' }));
    const session = store.selectSignal(selectSessionById('1'))();
    expect(session?.status).toBe('archived');
  });
});
```

#### CapabilitySettings Component Tests
```typescript
describe('CapabilitySettingsComponent', () => {
  it('should render secret fields as password inputs', () => {
    component.manifest = {
      requires_config: [{ key: 'API_KEY', type: 'secret', label: 'API Key' }]
    };
    fixture.detectChanges();
    
    const input = fixture.debugElement.query(By.css('input[type=password]'));
    expect(input).toBeTruthy();
  });

  it('should disable save when required fields are empty', () => {
    component.manifest = {
      requires_config: [{ key: 'KEY', type: 'text', required: true }]
    };
    fixture.detectChanges();
    
    const saveBtn = fixture.debugElement.query(By.css('[data-testid=save-btn]'));
    expect(saveBtn.nativeElement.disabled).toBeTrue();
  });
});
```

### 3.2 E2E Tests (Playwright)

```typescript
// e2e/session-workflow.spec.ts

test('complete session workflow', async ({ page }) => {
  // Login
  await page.goto('/login');
  await page.fill('[data-testid=username]', 'testuser');
  await page.fill('[data-testid=password]', 'password123');
  await page.click('[data-testid=login-btn]');
  await expect(page).toHaveURL('/sessions');

  // Create session
  await page.click('[data-testid=new-session-btn]');
  await page.fill('[data-testid=session-title]', 'E2E Test Session');
  await page.click('[data-testid=create-session-btn]');
  await expect(page.locator('[data-testid=chat-input]')).toBeVisible();

  // Send message and see streaming response
  await page.fill('[data-testid=chat-input]', 'Say hello in 5 words');
  await page.click('[data-testid=send-btn]');
  
  // Wait for streaming to complete
  await expect(page.locator('[data-testid=message-complete]')).toBeVisible({ timeout: 30000 });
  
  // Verify tool timeline if tools were used
  const toolTimeline = page.locator('[data-testid=tool-timeline]');
  // Tool timeline may or may not appear depending on response
});

test('provider management flow', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/settings/providers');
  
  await page.click('[data-testid=add-provider-btn]');
  await page.selectOption('[data-testid=provider-type]', 'openai');
  await page.fill('[data-testid=provider-name]', 'Test OpenAI');
  await page.fill('[data-testid=api-key-input]', 'sk-test-key');
  await page.click('[data-testid=save-provider-btn]');
  
  await expect(page.locator('text=Test OpenAI')).toBeVisible();
  // API key should be masked
  await expect(page.locator('text=sk-test-key')).not.toBeVisible();
});

test('capability hot-reload', async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto('/settings/capabilities');
  
  const initialCount = await page.locator('[data-testid=capability-card]').count();
  
  // Trigger reload
  await page.click('[data-testid=reload-capabilities-btn]');
  await expect(page.locator('[data-testid=reload-success]')).toBeVisible();
  
  // Count should remain same or increase if new files were added
  const newCount = await page.locator('[data-testid=capability-card]').count();
  expect(newCount).toBeGreaterThanOrEqual(initialCount);
});
```

---

## 4. Performance Tests

```python
# tests/performance/test_concurrent_sessions.py

@pytest.mark.asyncio
async def test_50_concurrent_websocket_sessions():
    """Backend handles 50 concurrent streaming sessions"""
    async def session_task(i):
        async with websockets.connect(f"ws://localhost:8000/ws/sessions/{i}?token={TOKEN}") as ws:
            await ws.send(json.dumps({"type": "user_message", "content": "Hello"}))
            await asyncio.wait_for(ws.recv(), timeout=30)
    
    start = time.time()
    await asyncio.gather(*[session_task(i) for i in range(50)])
    elapsed = time.time() - start
    assert elapsed < 60  # All 50 complete within 60 seconds
```

---

## 5. Security Tests

```python
# tests/security/test_security.py

def test_sql_injection_in_session_title(client, auth_headers):
    response = client.post(
        "/api/sessions",
        json={"title": "'; DROP TABLE sessions; --"},
        headers=auth_headers
    )
    assert response.status_code == 201  # Handled safely by ORM
    
    sessions = client.get("/api/sessions", headers=auth_headers).json()
    assert sessions["total"] >= 1  # Table still exists

def test_path_traversal_in_file_api(client, auth_headers):
    response = client.get(
        "/api/files/content?path=../../../etc/passwd",
        headers=auth_headers
    )
    assert response.status_code == 403

def test_jwt_tampered_token_rejected(client):
    response = client.get(
        "/api/sessions",
        headers={"Authorization": "Bearer tampered.token.here"}
    )
    assert response.status_code == 401

def test_other_user_session_inaccessible(client, user_a_headers, user_b_headers):
    create = client.post("/api/sessions", json={"title": "A's session"}, headers=user_a_headers)
    session_id = create.json()["id"]
    response = client.get(f"/api/sessions/{session_id}", headers=user_b_headers)
    assert response.status_code == 403
```

---

## 6. Test Coverage Targets

| Layer | Target Coverage |
|---|---|
| Backend unit tests | ≥ 80% line coverage |
| Backend integration tests | All API endpoints covered |
| Frontend unit tests | ≥ 70% line coverage |
| E2E critical paths | Login, session CRUD, provider management, capability toggle |
| Security tests | Path traversal, JWT, SQL injection, CORS |
| Performance tests | 50 concurrent sessions |

---

## 7. CI/CD Pipeline

```yaml
# .github/workflows/test.yml
on: [push, pull_request]

jobs:
  backend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.12' }
      - run: pip install -r requirements-dev.txt
      - run: pytest tests/ --cov=app --cov-report=xml --cov-fail-under=80
  
  frontend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: '20' }
      - run: npm ci
      - run: npm run test:ci
  
  e2e-tests:
    runs-on: ubuntu-latest
    needs: [backend-tests, frontend-tests]
    steps:
      - uses: actions/checkout@v4
      - run: docker compose up -d
      - run: npx playwright test
```
