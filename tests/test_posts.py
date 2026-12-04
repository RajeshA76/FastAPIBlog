import pytest
from httpx import AsyncClient
from tests.conftest import auth_header,create_test_user,login_user

# each test start with clean db so that posts will return empty list
@pytest.mark.anyio
async def test_get_posts_empty(client: AsyncClient): # client is automatically imported using pytest fixture
    response = await client.get("/api/posts")
    assert response.status_code == 200
    data = response.json()
    assert data["posts"] == []
    assert data["total"] == 0
    assert data["has_more"] is False

@pytest.mark.anyio
async def test_get_post_not_found(client: AsyncClient): 
    response = await client.get("/api/posts/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Post Not Found"


@pytest.mark.anyio
async def test_create_post_success(client: AsyncClient):
    user = await create_test_user(client)
    token = await login_user(client)
    headers = auth_header(token)

    response = await client.post(
        "/api/posts",
        json={
            "title": "My first post",
            "content": "this is the first post content",
        },
        headers= headers
    )

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "My first post"
    assert data["content"] == "this is the first post content"
    assert data["user_id"] == user["id"]
    assert "id" in data
    assert "date_posted" in data
    assert data["author"]["username"] == "testuser"

@pytest.mark.anyio
async def test_create_post_unauthorized(client: AsyncClient):
    response = await client.post(
        "/api/posts",
        json={
            "title": "My first post",
            "content": "this is the first post content",
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"

@pytest.mark.anyio
async def test_update_post_wrong_user(client: AsyncClient):
    user1 = await create_test_user(client,username="user1", email="user1@example.com")
    user2 = await create_test_user(client,username="user2",email="user2@example.com")
    token1 = await login_user(client,email="user1@example.com")
    token2 = await login_user(client,email="user2@example.com")
    header1 = auth_header(token1)
    header2  = auth_header(token2)

    response1 = await client.post(
        "/api/posts",
        json={
            "title": "My first post",
            "content": "this is the first post content",
        },
        headers= header1
    )

    post_id = response1.json()["id"]

    response2  = await client.patch(
        f"/api/posts/{post_id}",
        json={"title": "Hacked Title"},
        headers= header2
    )
    assert response2.status_code == 403
    assert response2.json()["detail"] == "Not Authorized"

@pytest.mark.anyio
async def test_get_posts_with_pagination(client: AsyncClient):
    await create_test_user(client)
    token = await login_user(client)
    headers = auth_header(token)

    for i in range(5):
        response = await client.post(
            "/api/posts",
            json={"title": f"Post {i}", "content": f"Content for post {i}"},
            headers=headers,
        )
        assert response.status_code == 201

    response = await client.get("/api/posts")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["posts"]) == 5
    assert data["has_more"] is False

    response = await client.get("/api/posts?limit=2")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["posts"]) == 2
    assert data["has_more"] is True

    response = await client.get("/api/posts?skip=2&limit=2")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["posts"]) == 2
    assert data["skip"] == 2
    assert data["limit"] == 2
