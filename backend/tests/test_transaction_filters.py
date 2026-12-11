# backend/tests/test_transaction_filters.py
import pytest
from fastapi.testclient import TestClient

PASSWORD = "longenough"


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_category(
    client: TestClient,
    headers: dict[str, str],
    name: str,
    parent_id: int | None = None,
) -> int:
    body: dict = {"name": name}
    if parent_id is None:
        body["classification"] = "expense"
    else:
        body["parent_id"] = parent_id
    return client.post("/categories", headers=headers, json=body).json()["id"]


def add(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    body = {
        "amount_cents": -1000,
        "occurred_on": "2026-12-01",
        "description": "Item",
        **overrides,
    }
    return client.post("/transactions", headers=headers, json=body).json()


def fetch(client: TestClient, headers: dict[str, str], **params) -> dict:
    response = client.get("/transactions", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def names(page: dict) -> list[str]:
    return [item["description"] for item in page["items"]]


def test_response_has_items_and_total(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers)

    page = fetch(client, headers)

    assert set(page) == {"items", "total"}
    assert page["total"] == 1


def test_empty_list_has_zero_total(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert fetch(client, headers) == {"items": [], "total": 0}


# --- dates ---------------------------------------------------------------


def test_date_range_includes_both_ends(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    for day in ("2026-11-30", "2026-12-01", "2026-12-15", "2026-12-31", "2027-01-01"):
        add(client, headers, occurred_on=day, description=day)

    page = fetch(client, headers, **{"from": "2026-12-01", "to": "2026-12-31"})

    assert names(page) == ["2026-12-31", "2026-12-15", "2026-12-01"]
    assert page["total"] == 3


def test_from_only_and_to_only(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    for day in ("2026-11-01", "2026-12-01", "2027-01-01"):
        add(client, headers, occurred_on=day, description=day)

    assert names(fetch(client, headers, **{"from": "2026-12-01"})) == [
        "2027-01-01",
        "2026-12-01",
    ]
    assert names(fetch(client, headers, to="2026-12-01")) == [
        "2026-12-01",
        "2026-11-01",
    ]


def test_single_day_range(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers, occurred_on="2026-12-01", description="on the day")
    add(client, headers, occurred_on="2026-12-02", description="next day")

    page = fetch(client, headers, **{"from": "2026-12-01", "to": "2026-12-01"})

    assert names(page) == ["on the day"]


def test_reversed_date_range_is_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = client.get(
        "/transactions",
        headers=headers,
        params={"from": "2026-12-31", "to": "2026-12-01"},
    )

    assert response.status_code == 422


def test_bad_date_is_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert (
        client.get(
            "/transactions", headers=headers, params={"from": "nope"}
        ).status_code
        == 422
    )


# --- categories ----------------------------------------------------------


def test_filter_by_category(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_category(client, headers, "Gym")
    add(client, headers, category_id=gym, description="membership")
    add(client, headers, description="uncategorised one")

    page = fetch(client, headers, category_id=gym)

    assert names(page) == ["membership"]


def test_category_filter_includes_subcategories(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    food = create_category(client, headers, "Food")
    groceries = create_category(client, headers, "Groceries", parent_id=food)
    other = create_category(client, headers, "Other")
    add(client, headers, category_id=food, description="in parent")
    add(client, headers, category_id=groceries, description="in child")
    add(client, headers, category_id=other, description="elsewhere")

    parent_page = fetch(client, headers, category_id=food)
    child_page = fetch(client, headers, category_id=groceries)

    assert sorted(names(parent_page)) == ["in child", "in parent"]
    assert names(child_page) == ["in child"]


def test_filter_uncategorised(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_category(client, headers, "Gym")
    add(client, headers, category_id=gym, description="categorised")
    add(client, headers, description="loose")

    page = fetch(client, headers, uncategorised="true")

    assert names(page) == ["loose"]


def test_category_and_uncategorised_together_is_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_category(client, headers, "Gym")

    response = client.get(
        "/transactions",
        headers=headers,
        params={"category_id": gym, "uncategorised": "true"},
    )

    assert response.status_code == 422


def test_archived_category_can_still_be_filtered(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_category(client, headers, "Gym")
    add(client, headers, category_id=gym, description="old membership")
    client.post(f"/categories/{gym}/archive", headers=headers)

    assert names(fetch(client, headers, category_id=gym)) == ["old membership"]


def test_unknown_category_filter_is_404(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    response = client.get(
        "/transactions", headers=headers, params={"category_id": 99999}
    )

    assert response.status_code == 404


def test_another_users_category_filter_is_404(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    alices = create_category(client, alice, "Gym")

    response = client.get("/transactions", headers=bob, params={"category_id": alices})

    assert response.status_code == 404


# --- direction -----------------------------------------------------------


def test_filter_money_in_and_out(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers, amount_cents=5000, description="salary")
    add(client, headers, amount_cents=-300, description="coffee")

    assert names(fetch(client, headers, direction="in")) == ["salary"]
    assert names(fetch(client, headers, direction="out")) == ["coffee"]


def test_bad_direction_is_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert (
        client.get(
            "/transactions", headers=headers, params={"direction": "sideways"}
        ).status_code
        == 422
    )


# --- search --------------------------------------------------------------


def test_search_is_case_insensitive_and_partial(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers, description="Woolworths Food")
    add(client, headers, description="Petrol")

    assert names(fetch(client, headers, q="WOOL")) == ["Woolworths Food"]
    assert names(fetch(client, headers, q="  food ")) == ["Woolworths Food"]


def test_blank_search_is_ignored(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers, description="a")
    add(client, headers, description="b")

    assert fetch(client, headers, q="   ")["total"] == 2


@pytest.mark.parametrize("term", ["50%", "a_b", "back\\slash"])
def test_search_treats_wildcards_as_plain_text(client: TestClient, term: str) -> None:
    headers = auth_headers(client, "alice@example.com")
    add(client, headers, description=f"Sale {term} off")
    add(client, headers, description="Sale 500 off")
    add(client, headers, description="axb")

    assert names(fetch(client, headers, q=term)) == [f"Sale {term} off"]


def test_search_too_long_is_rejected(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert (
        client.get(
            "/transactions", headers=headers, params={"q": "x" * 101}
        ).status_code
        == 422
    )


# --- combining -----------------------------------------------------------


def test_filters_combine_with_and(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    gym = create_category(client, headers, "Gym")
    add(
        client,
        headers,
        category_id=gym,
        amount_cents=-100,
        occurred_on="2026-12-05",
        description="match",
    )
    add(
        client,
        headers,
        category_id=gym,
        amount_cents=-100,
        occurred_on="2026-11-05",
        description="too early",
    )
    add(
        client,
        headers,
        category_id=gym,
        amount_cents=900,
        occurred_on="2026-12-05",
        description="money in",
    )
    add(
        client,
        headers,
        amount_cents=-100,
        occurred_on="2026-12-05",
        description="no category",
    )

    page = fetch(
        client,
        headers,
        category_id=gym,
        direction="out",
        **{"from": "2026-12-01"},
    )

    assert names(page) == ["match"]
    assert page["total"] == 1


# --- pagination ----------------------------------------------------------


def seed(client: TestClient, headers: dict[str, str], count: int) -> None:
    for number in range(count):
        add(client, headers, occurred_on="2026-12-01", description=f"item {number:02d}")


def test_limit_and_offset_page_through_the_list(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    seed(client, headers, 5)

    first = fetch(client, headers, limit=2, offset=0)
    second = fetch(client, headers, limit=2, offset=2)
    third = fetch(client, headers, limit=2, offset=4)

    # Newest first; same date, so the later insert comes first.
    assert names(first) == ["item 04", "item 03"]
    assert names(second) == ["item 02", "item 01"]
    assert names(third) == ["item 00"]
    assert first["total"] == second["total"] == third["total"] == 5


def test_pages_never_overlap_or_skip(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    seed(client, headers, 7)

    seen: list[int] = []
    for offset in range(0, 7, 3):
        seen += [
            item["id"]
            for item in fetch(client, headers, limit=3, offset=offset)["items"]
        ]

    assert len(seen) == len(set(seen)) == 7


def test_offset_past_the_end_is_empty_but_keeps_total(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    seed(client, headers, 3)

    page = fetch(client, headers, offset=50)

    assert page == {"items": [], "total": 3}


def test_default_page_size_is_50(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    seed(client, headers, 52)

    page = fetch(client, headers)

    assert len(page["items"]) == 50
    assert page["total"] == 52


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 201}, {"limit": -1}, {"offset": -1}, {"limit": "many"}],
)
def test_bad_paging_values_are_rejected(client: TestClient, params: dict) -> None:
    headers = auth_headers(client, "alice@example.com")

    assert (
        client.get("/transactions", headers=headers, params=params).status_code == 422
    )


def test_total_counts_matches_not_just_the_page(client: TestClient) -> None:
    headers = auth_headers(client, "alice@example.com")
    for number in range(6):
        add(client, headers, amount_cents=-100, description=f"out {number}")
    add(client, headers, amount_cents=100, description="in")

    page = fetch(client, headers, direction="out", limit=2)

    assert len(page["items"]) == 2
    assert page["total"] == 6


# --- isolation -----------------------------------------------------------


def test_filters_never_leak_another_users_transactions(client: TestClient) -> None:
    alice = auth_headers(client, "alice@example.com")
    bob = auth_headers(client, "bob@example.com")
    add(client, alice, description="alice secret", amount_cents=-100)

    for params in (
        {},
        {"q": "secret"},
        {"direction": "out"},
        {"uncategorised": "true"},
        {"from": "2000-01-01"},
    ):
        assert fetch(client, bob, **params) == {"items": [], "total": 0}
