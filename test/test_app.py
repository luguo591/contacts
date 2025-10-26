import pytest
from app.main import create_app, _store, _next_id, _lock, _init_default_data

@pytest.fixture(scope="module", autouse=True)
def reset_state():
    _store.clear()
    global _next_id
    _next_id = 1
    _init_default_data()
    yield

@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c

def test_health(client):
    rv = client.get("/health")
    assert rv.status_code == 200
    assert rv.json == {"ok": True}


def test_list_contacts_defaults(client):
    rv = client.get("/contacts")
    assert rv.status_code == 200
    data = rv.get_json()
    # 默认初始化 3 条，且按 id 逆序
    assert len(data) == 3
    assert [c["name"] for c in data] == ["Charlie", "Bob", "Alice"]
    assert data[0]["id"] > data[-1]["id"]


def test_create_contact_success(client):
    payload = {"name": "Daisy", "phone": "+1 614-000-0000"}
    rv = client.post("/contacts", json=payload)
    assert rv.status_code == 201
    body = rv.get_json()
    assert body["name"] == "Daisy"
    assert body["phone"] == "+1 614-000-0000"
    # 应该是第 4 个 id（默认已存在 3 条）
    assert body["id"] == 4


@pytest.mark.parametrize(
    "payload, contains",
    [
        ({}, "name is required"),
        ({"name": "NoPhone"}, "invalid phone"),
        ({"name": "BadPhone", "phone": "abc***"}, "invalid phone"),
    ],
)
def test_create_contact_validation_errors(client, payload, contains):
    rv = client.post("/contacts", json=payload)
    assert rv.status_code == 400
    assert contains in rv.get_json()["error"]


def test_get_contact_found(client):
    # 默认 id=1 存在（Alice）
    rv = client.get("/contacts/1")
    assert rv.status_code == 200
    assert rv.get_json()["name"] == "Alice"


def test_get_contact_not_found(client):
    rv = client.get("/contacts/9999")
    assert rv.status_code == 404
    assert rv.get_json()["error"] == "not found"


def test_update_contact_success(client):
    payload = {"name": "Alice Updated", "phone": "(555) 111-2222"}
    rv = client.put("/contacts/1", json=payload)
    assert rv.status_code == 200
    body = rv.get_json()
    assert body["id"] == 1
    assert body["name"] == "Alice Updated"
    assert body["phone"] == "(555) 111-2222"


def test_update_contact_not_found(client):
    rv = client.put("/contacts/4242", json={"name": "X", "phone": "614-111-1111"})
    assert rv.status_code == 404
    assert rv.get_json()["error"] == "not found"


def test_update_contact_validation_error(client):
    rv = client.put("/contacts/1", json={"name": "", "phone": "614"})
    assert rv.status_code == 400
    assert "name is required" in rv.get_json()["error"]


def test_delete_contact_success(client):
    # 先确认存在
    assert client.get("/contacts/2").status_code == 200
    # 删除
    rv = client.delete("/contacts/2")
    assert rv.status_code == 204
    # 再查应 404
    rv2 = client.get("/contacts/2")
    assert rv2.status_code == 404


def test_delete_contact_not_found(client):
    rv = client.delete("/contacts/999")
    assert rv.status_code == 404
    assert rv.get_json()["error"] == "not found"


def test_id_auto_increment_after_deletes(client):
    # 删掉一个现有记录
    assert client.delete("/contacts/3").status_code == 204
    # 新增两条，ID 应继续自增（不是复用 3）
    rv1 = client.post("/contacts", json={"name": "Eve", "phone": "614 333 0000"})
    rv2 = client.post("/contacts", json={"name": "Frank", "phone": "614 333 0001"})
    id1, id2 = rv1.get_json()["id"], rv2.get_json()["id"]
    assert (id1, id2) == (5, 6)


@pytest.mark.parametrize(
    "phone, ok",
    [
        ("+1 (555) 222-3333", True),
        ("614 222 3333", True),
        ("(614)222-3333", True),
        ("614.222.3333", False),   # 点号不在允许字符中
        ("ext 1234", False),       # 非法字母
    ],
)
def test_phone_allowed_chars(client, phone, ok):
    rv = client.post("/contacts", json={"name": "G", "phone": phone})
    if ok:
        assert rv.status_code == 201
    else:
        assert rv.status_code == 400
        assert "invalid phone" in rv.get_json()["error"]