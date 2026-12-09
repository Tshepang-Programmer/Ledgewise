from fastapi.testclient import TestClient

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_id(client: TestClient, headers: dict[str, str], **body) -> int:
    response = client.post("/categories", headers=headers, json=body)
    assert response.status_code == 201
    return response.json()["id"]


def patch(client: TestClient, headers: dict[str, str], category_id: int, **body):
    return client.patch(f"/categories/{category_id}", headers=headers, json=body)


def reorder(client: TestClient, headers: dict[str, str], ids: list[int]):
    return client.put("/categories/order", headers=headers, json={"ids": ids})


def rows(client: TestClient, headers: dict[str, str]) -> list[dict]:
    return client.get("/categories", headers=headers).json()


def row(client: TestClient, headers: dict[str, str], category_id: int) -> dict:
    return next(r for r in rows(client, headers) if r["id"] == category_id)


def group_ids(
    client: TestClient,
    headers: dict[str, str],
    classification: str,
    parent_id: int | None = None,
) -> list[int]:
    """Ids of one group of siblings, in the order the API lists them."""
    return [
        r["id"]
        for r in rows(client, headers)
        if r["classification"] == classification and r["parent_id"] == parent_id
    ]


# ---- editing icon, colour and description ----


def test_edit_icon_colour_and_description(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_id(client, headers, name="Gym", classification="expense")

    response = patch(
        client,
        headers,
        category_id,
        icon="heart",
        colour="rose",
        description="  Memberships and classes  ",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["icon"] == "heart"
    assert body["colour"] == "rose"
    assert body["description"] == "Memberships and classes"
    assert body["name"] == "Gym"


def test_only_the_fields_sent_are_changed(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_id(
        client, headers, name="Gym", classification="expense", icon="heart"
    )

    patch(client, headers, category_id, name="Fitness")

    changed = row(client, headers, category_id)
    assert changed["name"] == "Fitness"
    assert changed["icon"] == "heart"


def test_description_can_be_cleared(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_id(
        client, headers, name="Gym", classification="expense", description="Old"
    )

    assert (
        patch(client, headers, category_id, description=None).json()["description"]
        is None
    )


def test_a_blank_description_is_stored_as_none(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_id(
        client, headers, name="Gym", classification="expense", description="Old"
    )

    assert (
        patch(client, headers, category_id, description="   ").json()["description"]
        is None
    )


def test_edit_rejects_invalid_input(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    category_id = create_id(client, headers, name="Gym", classification="expense")

    for body in (
        {},
        {"icon": "rocket"},
        {"colour": "pink"},
        {"name": None},
        {"icon": None},
        {"name": "   "},
    ):
        response = client.patch(
            f"/categories/{category_id}", headers=headers, json=body
        )
        assert response.status_code == 422, body


def test_user_cannot_edit_someone_elses_category(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    category_id = create_id(client, alice, name="Gym", classification="expense")

    response = patch(client, bob, category_id, icon="heart", colour="rose")

    assert response.status_code == 404
    unchanged = row(client, alice, category_id)
    assert unchanged["icon"] == "tag"
    assert unchanged["colour"] == "emerald"


# ---- moving a category ----


def test_move_a_category_under_a_parent(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    create_id(client, headers, name="Classes", parent_id=gym)
    pets = create_id(client, headers, name="Pets", classification="expense")

    response = patch(client, headers, pets, parent_id=gym)

    assert response.status_code == 200
    assert response.json()["parent_id"] == gym
    assert response.json()["sort_order"] == 1  # after "Classes"


def test_move_a_subcategory_to_the_top_level(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    classes = create_id(client, headers, name="Classes", parent_id=gym)
    top_level_before = len(group_ids(client, headers, "expense"))

    response = patch(client, headers, classes, parent_id=None)

    assert response.status_code == 200
    assert response.json()["parent_id"] is None
    assert response.json()["sort_order"] == top_level_before  # appended last
    assert group_ids(client, headers, "expense")[-1] == classes


def test_move_to_the_same_parent_changes_nothing(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    classes = create_id(client, headers, name="Classes", parent_id=gym)

    response = patch(client, headers, classes, parent_id=gym)

    assert response.status_code == 200
    assert response.json()["parent_id"] == gym


def test_rename_and_move_in_one_request(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    pets = create_id(client, headers, name="Pets", classification="expense")

    body = patch(client, headers, pets, name="Animals", parent_id=gym).json()

    assert (body["name"], body["parent_id"]) == ("Animals", gym)


def test_cannot_move_a_category_under_itself(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")

    assert patch(client, headers, gym, parent_id=gym).status_code == 409


def test_cannot_move_a_parent_under_its_own_child(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    classes = create_id(client, headers, name="Classes", parent_id=gym)

    # Would be a cycle. It is refused because a child can't be a parent.
    assert patch(client, headers, gym, parent_id=classes).status_code == 409
    assert row(client, headers, gym)["parent_id"] is None


def test_cannot_move_under_a_subcategory(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    classes = create_id(client, headers, name="Classes", parent_id=gym)
    pets = create_id(client, headers, name="Pets", classification="expense")

    assert patch(client, headers, pets, parent_id=classes).status_code == 409


def test_a_category_with_subcategories_cannot_become_a_subcategory(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    create_id(client, headers, name="Classes", parent_id=gym)
    pets = create_id(client, headers, name="Pets", classification="expense")

    assert patch(client, headers, gym, parent_id=pets).status_code == 409


def test_cannot_move_to_a_parent_in_another_section(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    side = create_id(client, headers, name="Side hustle", classification="income")

    assert patch(client, headers, gym, parent_id=side).status_code == 409
    assert row(client, headers, gym)["parent_id"] is None


def test_cannot_move_an_active_category_under_an_archived_parent(
    client: TestClient,
) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    pets = create_id(client, headers, name="Pets", classification="expense")
    client.post(f"/categories/{gym}/archive", headers=headers)

    assert patch(client, headers, pets, parent_id=gym).status_code == 409


def test_move_to_an_unknown_parent_returns_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")

    assert patch(client, headers, gym, parent_id=999999).status_code == 404


def test_cannot_move_under_someone_elses_category(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    parent = create_id(client, alice, name="Gym", classification="expense")
    mine = create_id(client, bob, name="Pets", classification="expense")

    assert patch(client, bob, mine, parent_id=parent).status_code == 404


def test_move_with_a_name_clash_changes_nothing(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    create_id(client, headers, name="Other", parent_id=gym)
    pets = create_id(client, headers, name="Pets", classification="expense")
    vet = create_id(client, headers, name="Other", parent_id=pets)

    # Moving "Other" under Gym would duplicate the "Other" already there.
    response = patch(client, headers, vet, parent_id=gym)

    assert response.status_code == 409
    assert row(client, headers, vet)["parent_id"] == pets


# ---- reordering ----


def test_reorder_requires_login(client: TestClient) -> None:
    assert client.put("/categories/order", json={"ids": [1]}).status_code == 401


def test_reorder_top_level_categories(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    original = group_ids(client, headers, "expense")

    response = reorder(client, headers, list(reversed(original)))

    assert response.status_code == 200
    assert [r["id"] for r in response.json()] == list(reversed(original))
    assert group_ids(client, headers, "expense") == list(reversed(original))


def test_reorder_subcategories(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    first = create_id(client, headers, name="Classes", parent_id=gym)
    second = create_id(client, headers, name="Kit", parent_id=gym)

    reorder(client, headers, [second, first])

    assert group_ids(client, headers, "expense", parent_id=gym) == [second, first]


def test_reordering_one_group_leaves_others_alone(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    income_before = group_ids(client, headers, "income")

    reorder(client, headers, list(reversed(group_ids(client, headers, "expense"))))

    assert group_ids(client, headers, "income") == income_before


def test_reorder_must_include_every_category_in_the_group(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    original = group_ids(client, headers, "expense")

    assert reorder(client, headers, original[:-1]).status_code == 409
    assert group_ids(client, headers, "expense") == original


def test_reorder_includes_archived_siblings(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    original = group_ids(client, headers, "expense")
    client.post(f"/categories/{original[0]}/archive", headers=headers)

    assert reorder(client, headers, original[1:]).status_code == 409
    assert reorder(client, headers, list(reversed(original))).status_code == 200


def test_reorder_rejects_mixed_groups(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_id(client, headers, name="Gym", classification="expense")
    classes = create_id(client, headers, name="Classes", parent_id=gym)
    top = group_ids(client, headers, "expense")[0]

    assert reorder(client, headers, [top, classes]).status_code == 409


def test_reorder_rejects_duplicate_ids(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    first = group_ids(client, headers, "expense")[0]

    assert reorder(client, headers, [first, first]).status_code == 409


def test_reorder_rejects_an_empty_list(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert reorder(client, headers, []).status_code == 422


def test_reorder_unknown_category_returns_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    original = group_ids(client, headers, "expense")

    assert reorder(client, headers, [*original, 999999]).status_code == 404


def test_user_cannot_reorder_someone_elses_categories(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    alices = group_ids(client, alice, "expense")

    response = reorder(client, bob, list(reversed(alices)))

    assert response.status_code == 404
    assert group_ids(client, alice, "expense") == alices
