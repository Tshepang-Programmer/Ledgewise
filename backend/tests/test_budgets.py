# backend/tests/test_budgets.py
"""Budgets: limits, spent, planned, totals and ownership.

"Today" is fixed at 15 Dec 2026 by the `today` fixture. The signed-in user is set
with a dependency override, so these tests don't depend on the login endpoints.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependencies import get_current_user
from app.main import app
from app.models.budget import Budget
from app.models.category import Category, Classification
from app.models.payment_plan import PaymentPlan, PlanPayment
from app.models.transaction import Transaction
from app.models.user import User

pytestmark = pytest.mark.usefixtures("today")


# --- helpers ---------------------------------------------------------------


def make_user(db: Session, email: str) -> User:
    user = User(email=email, hashed_password="not-a-real-hash")
    db.add(user)
    db.commit()
    return user


def act_as(user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user


def make_category(
    db: Session,
    user: User,
    name: str,
    classification: Classification = Classification.EXPENSE,
    parent: Category | None = None,
    archived: bool = False,
) -> Category:
    category = Category(
        user_id=user.id,
        parent_id=parent.id if parent else None,
        name=name,
        classification=classification,
        icon="cart",
        colour="amber",
        is_archived=archived,
    )
    db.add(category)
    db.commit()
    return category


def make_transaction(
    db: Session, user: User, category: Category, cents: int, on: date
) -> None:
    db.add(
        Transaction(
            user_id=user.id,
            category_id=category.id,
            amount_cents=cents,
            occurred_on=on,
            description="test",
        )
    )
    db.commit()


def make_plan(
    db: Session, user: User, category: Category, name: str, cents: int, start: date
) -> PaymentPlan:
    plan = PaymentPlan(
        user_id=user.id,
        category_id=category.id,
        plan_type="bill",
        name=name,
        amount_cents=cents,
        frequency="monthly",
        start_date=start,
    )
    db.add(plan)
    db.commit()
    return plan


def settle(db: Session, plan: PaymentPlan, due: date, status: str) -> None:
    paid = status == "paid"
    db.add(
        PlanPayment(
            plan_id=plan.id,
            user_id=plan.user_id,
            due_date=due,
            status=status,
            amount_cents=plan.amount_cents if paid else None,
            paid_on=due if paid else None,
        )
    )
    db.commit()


def make_budget(db: Session, user: User, category: Category, cents: int) -> Budget:
    budget = Budget(user_id=user.id, category_id=category.id, amount_cents=cents)
    db.add(budget)
    db.commit()
    return budget


def month_items(client: TestClient, month: str = "2026-12") -> list[dict[str, object]]:
    response = client.get("/budgets", params={"month": month})
    assert response.status_code == 200
    return response.json()["items"]


@pytest.fixture
def me(db_session: Session) -> User:
    user = make_user(db_session, "me@example.com")
    act_as(user)
    return user


@pytest.fixture
def groceries(db_session: Session, me: User) -> Category:
    return make_category(db_session, me, "Groceries")


# --- create ----------------------------------------------------------------


def test_requires_login(client: TestClient) -> None:
    assert client.get("/budgets").status_code == 401


def test_create_budget_starts_with_nothing_spent(
    client: TestClient, groceries: Category
) -> None:
    response = client.post(
        "/budgets", json={"category_id": groceries.id, "amount_cents": 500_000}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["category_name"] == "Groceries"
    assert body["amount_cents"] == 500_000
    assert body["spent_cents"] == 0
    assert body["planned_cents"] == 0
    assert body["remaining_cents"] == 500_000
    assert body["status"] == "ok"


@pytest.mark.parametrize("classification", ["debt", "investment"])
def test_debt_and_investment_categories_can_have_budgets(
    client: TestClient,
    db_session: Session,
    me: User,
    classification: str,
) -> None:
    category = make_category(db_session, me, "Section", Classification(classification))
    response = client.post(
        "/budgets", json={"category_id": category.id, "amount_cents": 100_000}
    )
    assert response.status_code == 201


def test_income_category_is_refused(
    client: TestClient, db_session: Session, me: User
) -> None:
    salary = make_category(db_session, me, "Salary", Classification.INCOME)
    response = client.post(
        "/budgets", json={"category_id": salary.id, "amount_cents": 100_000}
    )
    assert response.status_code == 422


def test_archived_category_is_refused(
    client: TestClient, db_session: Session, me: User
) -> None:
    old = make_category(db_session, me, "Old", archived=True)
    response = client.post(
        "/budgets", json={"category_id": old.id, "amount_cents": 100_000}
    )
    assert response.status_code == 409


def test_second_budget_on_a_category_is_refused(
    client: TestClient, groceries: Category
) -> None:
    body = {"category_id": groceries.id, "amount_cents": 100_000}
    assert client.post("/budgets", json=body).status_code == 201
    assert client.post("/budgets", json=body).status_code == 409


@pytest.mark.parametrize("amount", [0, -5])
def test_limit_must_be_positive(
    client: TestClient, groceries: Category, amount: int
) -> None:
    response = client.post(
        "/budgets", json={"category_id": groceries.id, "amount_cents": amount}
    )
    assert response.status_code == 422


def test_unknown_category_is_404(client: TestClient, me: User) -> None:
    response = client.post(
        "/budgets", json={"category_id": 999_999, "amount_cents": 100_000}
    )
    assert response.status_code == 404


# --- spent -----------------------------------------------------------------


def test_spent_counts_only_the_month(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, groceries, -1_000, date(2026, 11, 30))
    make_transaction(db_session, me, groceries, -2_000, date(2026, 12, 1))
    make_transaction(db_session, me, groceries, -4_000, date(2026, 12, 31))
    make_transaction(db_session, me, groceries, -8_000, date(2027, 1, 1))
    [item] = month_items(client)
    assert item["spent_cents"] == 6_000


def test_spent_includes_subcategories(
    client: TestClient, db_session: Session, me: User
) -> None:
    housing = make_category(db_session, me, "Housing")
    rent = make_category(db_session, me, "Rent", parent=housing)
    make_budget(db_session, me, housing, 1_000_000)
    make_transaction(db_session, me, housing, -10_000, date(2026, 12, 3))
    make_transaction(db_session, me, rent, -30_000, date(2026, 12, 4))
    [item] = month_items(client)
    assert item["spent_cents"] == 40_000


def test_spent_ignores_other_categories(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    fuel = make_category(db_session, me, "Fuel")
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, fuel, -9_000, date(2026, 12, 3))
    [item] = month_items(client)
    assert item["spent_cents"] == 0


def test_a_refund_reduces_spent(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, groceries, -50_000, date(2026, 12, 3))
    make_transaction(db_session, me, groceries, 20_000, date(2026, 12, 5))
    [item] = month_items(client)
    assert item["spent_cents"] == 30_000


def test_spent_never_goes_below_zero(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, groceries, -10_000, date(2026, 12, 3))
    make_transaction(db_session, me, groceries, 25_000, date(2026, 12, 5))
    [item] = month_items(client)
    assert item["spent_cents"] == 0


# --- planned ---------------------------------------------------------------


def test_planned_counts_unpaid_bills_only(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 1_000_000)
    overdue = make_plan(db_session, me, groceries, "A", 30_000, date(2026, 12, 5))
    paid = make_plan(db_session, me, groceries, "B", 40_000, date(2026, 12, 10))
    skipped = make_plan(db_session, me, groceries, "C", 50_000, date(2026, 12, 12))
    make_plan(db_session, me, groceries, "D", 25_000, date(2026, 12, 20))
    settle(db_session, paid, date(2026, 12, 10), "paid")
    settle(db_session, skipped, date(2026, 12, 12), "skipped")
    assert overdue.id != paid.id

    [item] = month_items(client)
    assert item["planned_cents"] == 55_000  # A overdue + D upcoming
    assert item["overdue_cents"] == 30_000  # only A is dated before today
    assert item["remaining_cents"] == 1_000_000 - 55_000


def test_planned_in_a_subcategory_counts_for_the_parent(
    client: TestClient, db_session: Session, me: User
) -> None:
    housing = make_category(db_session, me, "Housing")
    rent = make_category(db_session, me, "Rent", parent=housing)
    make_budget(db_session, me, housing, 1_000_000)
    make_plan(db_session, me, rent, "Rent", 800_000, date(2026, 12, 28))
    [item] = month_items(client)
    assert item["planned_cents"] == 800_000


def test_planned_belongs_to_its_own_month(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 1_000_000)
    make_plan(db_session, me, groceries, "Monthly", 20_000, date(2026, 12, 20))
    [january] = month_items(client, "2027-01")
    assert january["planned_cents"] == 20_000  # the January due date
    [november] = month_items(client, "2026-11")
    assert november["planned_cents"] == 0  # the plan had not started


# --- remaining, percent, status --------------------------------------------


def test_figures_and_near_status(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, groceries, -50_000, date(2026, 12, 3))
    make_plan(db_session, me, groceries, "Bill", 30_000, date(2026, 12, 20))
    [item] = month_items(client)
    assert item["remaining_cents"] == 20_000
    assert item["spent_percent"] == 50
    assert item["committed_percent"] == 80
    assert item["status"] == "near"


def test_over_status_when_spent_and_planned_exceed_the_limit(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, groceries, -90_000, date(2026, 12, 3))
    make_plan(db_session, me, groceries, "Bill", 20_000, date(2026, 12, 20))
    [item] = month_items(client)
    assert item["remaining_cents"] == -10_000
    assert item["status"] == "over"


def test_ok_status_when_well_under(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, groceries, -10_000, date(2026, 12, 3))
    [item] = month_items(client)
    assert item["status"] == "ok"


# --- the month parameter and totals ----------------------------------------


def test_month_defaults_to_the_current_month(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, me, groceries, -7_000, date(2026, 12, 3))
    response = client.get("/budgets")
    assert response.status_code == 200
    assert response.json()["month"] == "2026-12"
    assert response.json()["items"][0]["spent_cents"] == 7_000


@pytest.mark.parametrize("month", ["2026-13", "2026-00", "december", "2026-1", "1999-12"])
def test_bad_month_is_422(client: TestClient, me: User, month: str) -> None:
    assert client.get("/budgets", params={"month": month}).status_code == 422


def test_totals_add_up_the_budgets(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    fuel = make_category(db_session, me, "Fuel")
    make_budget(db_session, me, groceries, 100_000)
    make_budget(db_session, me, fuel, 50_000)
    make_transaction(db_session, me, groceries, -10_000, date(2026, 12, 3))
    make_transaction(db_session, me, fuel, -5_000, date(2026, 12, 4))
    totals = client.get("/budgets", params={"month": "2026-12"}).json()["totals"]
    assert totals == {
        "amount_cents": 150_000,
        "spent_cents": 15_000,
        "planned_cents": 0,
        "remaining_cents": 135_000,
    }


def test_totals_do_not_count_a_child_budget_twice(
    client: TestClient, db_session: Session, me: User
) -> None:
    housing = make_category(db_session, me, "Housing")
    rent = make_category(db_session, me, "Rent", parent=housing)
    make_budget(db_session, me, housing, 100_000)
    make_budget(db_session, me, rent, 50_000)
    make_transaction(db_session, me, rent, -30_000, date(2026, 12, 4))
    body = client.get("/budgets", params={"month": "2026-12"}).json()
    assert len(body["items"]) == 2
    assert body["totals"]["amount_cents"] == 100_000
    assert body["totals"]["spent_cents"] == 30_000


# --- update and delete -----------------------------------------------------


def test_update_changes_the_limit(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    budget = make_budget(db_session, me, groceries, 100_000)
    response = client.patch(f"/budgets/{budget.id}", json={"amount_cents": 250_000})
    assert response.status_code == 200
    assert response.json()["amount_cents"] == 250_000
    assert response.json()["remaining_cents"] == 250_000


def test_update_rejects_a_zero_limit(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    budget = make_budget(db_session, me, groceries, 100_000)
    response = client.patch(f"/budgets/{budget.id}", json={"amount_cents": 0})
    assert response.status_code == 422


def test_delete_removes_the_budget(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    budget = make_budget(db_session, me, groceries, 100_000)
    assert client.delete(f"/budgets/{budget.id}").status_code == 204
    assert month_items(client) == []


def test_archiving_a_category_keeps_its_budget_and_flags_it(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    make_budget(db_session, me, groceries, 100_000)
    assert client.post(f"/categories/{groceries.id}/archive").status_code == 200
    [item] = month_items(client)
    assert item["category_archived"] is True


def test_deleting_a_category_deletes_its_budget(
    client: TestClient, db_session: Session, me: User
) -> None:
    gone = make_category(db_session, me, "Gone", archived=True)
    make_budget(db_session, me, gone, 100_000)
    assert client.delete(f"/categories/{gone.id}").status_code == 204
    count = db_session.scalar(select(func.count()).select_from(Budget))
    assert count == 0


# --- other users -----------------------------------------------------------


def test_cannot_budget_another_users_category(
    client: TestClient, db_session: Session, me: User
) -> None:
    other = make_user(db_session, "other@example.com")
    theirs = make_category(db_session, other, "Theirs")
    response = client.post(
        "/budgets", json={"category_id": theirs.id, "amount_cents": 100_000}
    )
    assert response.status_code == 404


def test_list_shows_only_my_budgets(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    other = make_user(db_session, "other@example.com")
    theirs = make_category(db_session, other, "Theirs")
    make_budget(db_session, me, groceries, 100_000)
    make_budget(db_session, other, theirs, 999_000)
    items = month_items(client)
    assert [item["category_name"] for item in items] == ["Groceries"]


def test_other_users_spending_does_not_count(
    client: TestClient, db_session: Session, me: User, groceries: Category
) -> None:
    other = make_user(db_session, "other@example.com")
    make_budget(db_session, me, groceries, 100_000)
    make_transaction(db_session, other, groceries, -50_000, date(2026, 12, 3))
    [item] = month_items(client)
    assert item["spent_cents"] == 0


def test_cannot_update_or_delete_another_users_budget(
    client: TestClient, db_session: Session, me: User
) -> None:
    other = make_user(db_session, "other@example.com")
    theirs = make_category(db_session, other, "Theirs")
    budget = make_budget(db_session, other, theirs, 100_000)
    patch = client.patch(f"/budgets/{budget.id}", json={"amount_cents": 1})
    assert patch.status_code == 404
    assert client.delete(f"/budgets/{budget.id}").status_code == 404
    still = db_session.scalar(select(Budget.amount_cents).where(Budget.id == budget.id))
    assert still == 100_000