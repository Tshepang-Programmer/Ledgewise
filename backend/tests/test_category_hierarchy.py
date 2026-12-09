from fastapi.testclient import TestClient

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create(client: TestClient, headers: dict[str, str], **body):
    return client.post("/categories", headers=headers, json=body)


def create_id(client: TestClient, headers: dict[str, str], **body) -> int:
    response = create(client, headers, **body)
    assert response.status_code == 201
    return response.json()["id"]


def test_create_a_subcategory(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")

    response = create(client, headers, name="Classes", parent_id=parent)

    assert response.status_code == 201
    body = response.json()
    assert body["parent_id"] == parent
    assert body["classification"] == "expense"


def test_subcategory_takes_its_parents_section(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Side hustle", classification="income")

    body = create(client, headers, name="Tutoring", parent_id=parent).json()

    assert body["classification"] == "income"


def test_matching_classification_is_accepted(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")

    response = create(
        client, headers, name="Classes", classification="expense", parent_id=parent
    )

    assert response.status_code == 201


def test_a_different_classification_is_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")

    response = create(
        client, headers, name="Classes", classification="income", parent_id=parent
    )

    assert response.status_code == 409


def test_subcategory_inherits_icon_and_colour_unless_given(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(
        client,
        headers,
        name="Gym",
        classification="expense",
        icon="heart",
        colour="rose",
    )

    inherited = create(client, headers, name="Classes", parent_id=parent).json()
    chosen = create(
        client, headers, name="Kit", parent_id=parent, icon="cart", colour="amber"
    ).json()

    assert (inherited["icon"], inherited["colour"]) == ("heart", "rose")
    assert (chosen["icon"], chosen["colour"]) == ("cart", "amber")


def test_a_subcategory_cannot_have_subcategories(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")
    child = create_id(client, headers, name="Classes", parent_id=parent)

    response = create(client, headers, name="Yoga", parent_id=child)

    assert response.status_code == 409


def test_top_level_category_needs_a_classification(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert create(client, headers, name="Gym").status_code == 422


def test_unknown_parent_returns_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert create(client, headers, name="Classes", parent_id=999999).status_code == 404


def test_cannot_use_someone_elses_category_as_a_parent(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    parent = create_id(client, alice, name="Gym", classification="expense")

    response = create(client, bob, name="Classes", parent_id=parent)

    assert response.status_code == 404


def test_cannot_add_a_subcategory_to_an_archived_parent(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")
    client.post(f"/categories/{parent}/archive", headers=headers)

    response = create(client, headers, name="Classes", parent_id=parent)

    assert response.status_code == 409


def test_duplicate_name_under_the_same_parent_returns_409(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")
    create_id(client, headers, name="Classes", parent_id=parent)

    assert create(client, headers, name="CLASSES", parent_id=parent).status_code == 409


def test_same_subcategory_name_under_different_parents_is_allowed(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    pets = create_id(client, headers, name="Pets", classification="expense")

    assert create(client, headers, name="Other", parent_id=gym).status_code == 201
    assert create(client, headers, name="Other", parent_id=pets).status_code == 201


def test_a_subcategory_may_share_a_name_with_a_top_level_category(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")

    # "Groceries" is a default top-level Expense category.
    response = create(client, headers, name="Groceries", parent_id=parent)

    assert response.status_code == 201


def test_subcategories_are_ordered_among_their_siblings(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")

    first = create(client, headers, name="Classes", parent_id=parent).json()
    second = create(client, headers, name="Kit", parent_id=parent).json()

    assert (first["sort_order"], second["sort_order"]) == (0, 1)


def test_subcategories_appear_in_the_list_with_their_parent_id(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")
    child = create_id(client, headers, name="Classes", parent_id=parent)

    rows = client.get("/categories", headers=headers).json()

    match = next(row for row in rows if row["id"] == child)
    assert match["parent_id"] == parent


def test_archiving_a_parent_archives_subcategories_created_through_the_api(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    parent = create_id(client, headers, name="Gym", classification="expense")
    child = create_id(client, headers, name="Classes", parent_id=parent)

    client.post(f"/categories/{parent}/archive", headers=headers)

    rows = client.get("/categories", headers=headers).json()
    assert next(r for r in rows if r["id"] == child)["is_archived"] is True
