import pytest


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_docs(client):
    assert client.get("/docs").status_code == 200


def ids(items):
    return sorted(item["id"] for item in items)


# --- users ---


def test_create_user_defaults(client):
    resp = client.post("/v1/users", json={"email": "a@example.com", "display_name": "Anna"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["role"] == "operator"
    assert body["id"] == 1
    assert body["created_at"]


def test_create_user_admin(client):
    resp = client.post(
        "/v1/users", json={"email": "a@example.com", "display_name": "Anna", "role": "admin"}
    )
    assert resp.json()["role"] == "admin"


def test_duplicate_email_returns_409(client, user):
    resp = client.post("/v1/users", json={"email": user["email"], "display_name": "Copy"})
    assert resp.status_code == 409
    assert "email" in resp.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "nope", "display_name": "X"},
        {"email": "a@example.com", "display_name": "X", "role": "boss"},
        {"email": "a@example.com"},
        {"email": "a@example.com", "display_name": "X", "id": 5},
    ],
)
def test_invalid_user_returns_422(client, payload):
    assert client.post("/v1/users", json=payload).status_code == 422


def test_list_and_get_user(client, user):
    assert [u["id"] for u in client.get("/v1/users").json()] == [user["id"]]
    assert client.get(f"/v1/users/{user['id']}").json() == user


def test_patch_user(client, user):
    resp = client.patch(f"/v1/users/{user['id']}", json={"display_name": "Renamed"})
    assert resp.status_code == 200
    assert resp.json()["display_name"] == "Renamed"
    assert resp.json()["email"] == user["email"]


def test_delete_user(client, user):
    assert client.delete(f"/v1/users/{user['id']}").status_code == 204
    assert client.get("/v1/users").json() == []


@pytest.mark.parametrize("resource", ["users", "projects", "labels", "tasks", "comments"])
def test_missing_item_returns_404(client, resource):
    assert client.get(f"/v1/{resource}/999").status_code == 404
    assert client.patch(f"/v1/{resource}/999", json={}).status_code == 404
    assert client.delete(f"/v1/{resource}/999").status_code == 404


# --- projects ---


def test_project_crud(client):
    created = client.post("/v1/projects", json={"name": "Сайт", "description": "Редизайн"})
    assert created.status_code == 201
    assert created.json()["description"] == "Редизайн"

    patched = client.patch(f"/v1/projects/{created.json()['id']}", json={"name": "Портал"})
    assert patched.json()["name"] == "Портал"
    assert patched.json()["description"] == "Редизайн"

    assert client.delete(f"/v1/projects/{created.json()['id']}").status_code == 204
    assert client.get("/v1/projects").json() == []


def test_project_requires_name(client):
    assert client.post("/v1/projects", json={}).status_code == 422


# --- labels ---


def test_label_defaults_and_validation(client):
    created = client.post("/v1/labels", json={"name": "bug"})
    assert created.status_code == 201
    assert created.json()["color"] == "#6b7280"

    assert client.post("/v1/labels", json={"name": "bug"}).status_code == 409
    assert client.post("/v1/labels", json={"name": "x", "color": "red"}).status_code == 422


# --- tasks ---


def test_task_defaults(client, task):
    assert task["status"] == "open"
    assert task["priority"] == "medium"


def test_task_links(client, task, project, user):
    assert task["project_id"] == project["id"]
    assert task["assignee_id"] == user["id"]


@pytest.mark.parametrize("field", ["project_id", "assignee_id", "label_id"])
def test_task_with_missing_relation_returns_409(client, field):
    resp = client.post("/v1/tasks", json={"project_id": 1, field: 999, "title": "Тест"})
    assert resp.status_code == 409


def test_task_requires_existing_project(client):
    assert client.post("/v1/tasks", json={"project_id": 999, "title": "t"}).status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "closed"},
        {"priority": "urgent"},
        {"title": ""},
        {"created_at": "2026-01-01T00:00:00Z"},
    ],
)
def test_invalid_task_returns_422(client, project, payload):
    assert (
        client.post("/v1/tasks", json={"project_id": project["id"], **payload}).status_code == 422
    )


def test_patch_task_status(client, task):
    resp = client.patch(f"/v1/tasks/{task['id']}", json={"status": "done"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "done"
    assert resp.json()["title"] == task["title"]
    assert resp.json()["updated_at"] >= task["updated_at"]


def test_patch_task_to_missing_project_returns_409(client, task):
    assert client.patch(f"/v1/tasks/{task['id']}", json={"project_id": 999}).status_code == 409


def test_tasks_filter_by_project_and_status(client, project, user):
    first = client.post("/v1/tasks", json={"project_id": project["id"], "title": "1"}).json()
    done = client.post(
        "/v1/tasks", json={"project_id": project["id"], "title": "2", "status": "done"}
    ).json()
    other = client.post("/v1/projects", json={"name": "Другой"}).json()
    client.post("/v1/tasks", json={"project_id": other["id"], "title": "3"})

    assert ids(client.get("/v1/tasks").json()) == [first["id"], done["id"], 3]
    assert ids(client.get(f"/v1/tasks?project_id={project['id']}").json()) == [
        first["id"],
        done["id"],
    ]
    assert ids(client.get(f"/v1/tasks?project_id={project['id']}&status=open").json()) == [
        first["id"]
    ]
    assert ids(client.get("/v1/tasks?status=done").json()) == [done["id"]]
    assert client.get("/v1/tasks?project_id=999").json() == []


def test_tasks_filter_invalid_status_returns_422(client):
    assert client.get("/v1/tasks?status=bad").status_code == 422


def test_deleting_assignee_clears_field(client, task, user):
    assert client.delete(f"/v1/users/{user['id']}").status_code == 204
    assert client.get(f"/v1/tasks/{task['id']}").json()["assignee_id"] is None


def test_deleting_label_clears_field(client, project):
    label = client.post("/v1/labels", json={"name": "bug"}).json()
    task = client.post(
        "/v1/tasks", json={"project_id": project["id"], "label_id": label["id"], "title": "t"}
    ).json()
    assert client.delete(f"/v1/labels/{label['id']}").status_code == 204
    assert client.get(f"/v1/tasks/{task['id']}").json()["label_id"] is None


# --- comments ---


def test_comment_crud(client, comment, task, user):
    assert comment["task_id"] == task["id"]
    assert comment["author_id"] == user["id"]

    patched = client.patch(f"/v1/comments/{comment['id']}", json={"body": "Изменено"})
    assert patched.json()["body"] == "Изменено"

    assert client.delete(f"/v1/comments/{comment['id']}").status_code == 204
    assert client.get("/v1/comments").json() == []


@pytest.mark.parametrize("body", ["", "   "])
def test_empty_comment_returns_422(client, task, user, body):
    resp = client.post(
        "/v1/comments", json={"task_id": task["id"], "author_id": user["id"], "body": body}
    )
    assert resp.status_code == 422


def test_comment_with_missing_relation_returns_409(client, user):
    resp = client.post("/v1/comments", json={"task_id": 999, "author_id": user["id"], "body": "x"})
    assert resp.status_code == 409


def test_comments_filter_by_task(client, comment, task):
    other = client.post(
        "/v1/tasks", json={"project_id": task["project_id"], "title": "Другая"}
    ).json()
    second = client.post(
        "/v1/comments",
        json={"task_id": other["id"], "author_id": comment["author_id"], "body": "y"},
    ).json()

    assert ids(client.get("/v1/comments").json()) == [comment["id"], second["id"]]
    assert ids(client.get(f"/v1/comments?task_id={task['id']}").json()) == [comment["id"]]
    assert client.get("/v1/comments?task_id=999").json() == []


def test_user_with_comments_cannot_be_deleted(client, comment, user):
    resp = client.delete(f"/v1/users/{user['id']}")
    assert resp.status_code == 409
    assert client.get(f"/v1/users/{user['id']}").status_code == 200


def test_deleting_task_removes_comments(client, comment, task):
    assert client.delete(f"/v1/tasks/{task['id']}").status_code == 204
    assert client.get("/v1/comments").json() == []


def test_deleting_project_removes_tasks_and_comments(client, comment, task, project):
    assert client.delete(f"/v1/projects/{project['id']}").status_code == 204
    assert client.get("/v1/tasks").json() == []
    assert client.get("/v1/comments").json() == []
