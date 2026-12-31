import pytest
from app import create_app
from questions import QUIZZES

@pytest.fixture
def client(tmp_path):
    return create_app(str(tmp_path / "t.db"), "test").test_client()

def token(c):
    c.get("/register")
    with c.session_transaction() as s:
        return s["csrf"]

def register(c):
    c.post("/register", data={"csrf": token(c), "username": "asha", "password": "password123"})

def test_post_without_csrf_is_rejected(client):
    assert client.post("/register", data={}).status_code == 400

def test_quiz_needs_login(client):
    assert client.get("/quiz/Python").status_code == 302

@pytest.mark.parametrize("correct,listed", [(5, True), (4, True), (3, False)])
def test_pass_mark(client, correct, listed):
    register(client)
    client.get("/quiz/Python")
    data = {f"q{i}": q["answer"] for i, q in enumerate(QUIZZES["Python"][:correct])}
    with client.session_transaction() as s:
        data["csrf"] = s["csrf"]
    client.post("/quiz/Python", data=data)
    assert (b"<td>asha</td>" in client.get("/").data) is listed
