
def test_customer_can_submit_complaint(client, login):
    headers = login("customer@test.com")

    response = client.post(
        "/complaints",
        headers=headers,
        json={
            "parlour_id": 1,
            "text": "The ice cream was melted and tasted bad."
        }
    )

    assert response.status_code == 201
    data = response.json()

    assert data["parlour_id"] == 1
    assert data["category"] in [
        "quality", "delay", "billing",
        "staff", "hygiene", "other"
    ]
    assert "needs_review" in data


def test_complaint_with_invalid_parlour(client, login):
    headers = login("customer@test.com")

    response = client.post(
        "/complaints",
        headers=headers,
        json={
            "parlour_id": 999,
            "text": "The ice cream was melted and tasted bad."
        }
    )

    assert response.status_code == 404


def test_customer_cannot_view_complaints(client, login):
    headers = login("customer@test.com")

    response = client.get("/complaints", headers=headers)

    assert response.status_code == 403


def test_customer_cannot_search_similar_complaints(client, login):
    headers = login("customer@test.com")

    response = client.get(
        "/complaints/similar?q=poor quality",
        headers=headers
    )

    assert response.status_code == 403


def test_manager_sees_only_own_parlour_complaints(client, login):
    headers = login("manager1@test.com")

    response = client.get("/complaints", headers=headers)

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert all(item["parlour_id"] == 1 for item in data)


def test_other_manager_sees_only_their_complaints(client, login):
    headers = login("manager2@test.com")

    response = client.get("/complaints", headers=headers)

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert all(item["parlour_id"] == 2 for item in data)


def test_admin_can_view_all_complaints(client, login):
    headers = login("admin@test.com")

    response = client.get("/complaints", headers=headers)

    assert response.status_code == 200
    assert len(response.json()) == 3


def test_manager_can_search_similar_complaints(client, login):
    headers = login("manager1@test.com")

    response = client.get(
        "/complaints/similar?q=ice cream quality&k=2",
        headers=headers
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert all(item["id"] in [1, 2] for item in data)

    scores = [item["score"] for item in data]
    assert scores == sorted(scores, reverse=True)


def test_similar_search_rejects_short_query(client, login):
    headers = login("manager1@test.com")

    response = client.get(
        "/complaints/similar?q=ab",
        headers=headers
    )

    assert response.status_code == 422


def test_similar_search_rejects_invalid_k(client, login):
    headers = login("manager1@test.com")

    response = client.get(
        "/complaints/similar?q=quality&k=11",
        headers=headers
    )

    assert response.status_code == 422
