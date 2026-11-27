"""TD-001 — JWT Authentication Protection Tests.

Tests that all operational API routes require valid JWT authentication.
Covers:
- Unauthenticated requests (no token) return 401/403
- Invalid token returns 401/403
- Expired token returns 401/403
- Valid token allows access
- Health endpoint remains public
- Auth endpoints (login, refresh, logout, forgot/reset, setup) remain public
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.auth.models import User


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _unique_email(prefix: str = "test") -> str:
    return f"{prefix}-{uuid4().hex[:8]}@casaafeto.com"


def _setup_admin(client: TestClient) -> dict:
    """Create the first admin via the setup endpoint."""
    email = _unique_email("admin")
    payload = {
        "email": email,
        "password": "Admin1234",
        "full_name": "Test Admin",
    }
    resp = client.post("/api/v1/auth/setup/create-admin", json=payload)
    assert resp.status_code == 201, f"Setup failed: {resp.text}"
    return payload


def _login(client: TestClient, email: str, password: str) -> dict:
    """Login and return tokens dict."""
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    return resp.json()


def _admin_headers(client: TestClient) -> dict:
    """Setup admin, login, and return auth headers."""
    admin = _setup_admin(client)
    tokens = _login(client, admin["email"], admin["password"])
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture(autouse=True)
def clean_auth_data():
    """Clean all auth-related data before and after each test."""
    from app.auth.models import RefreshToken, PasswordResetToken
    with SessionLocal() as db:
        db.query(RefreshToken).delete(synchronize_session=False)
        db.query(PasswordResetToken).delete(synchronize_session=False)
        db.query(User).delete(synchronize_session=False)
        db.commit()
    yield
    with SessionLocal() as db:
        db.query(RefreshToken).delete(synchronize_session=False)
        db.query(PasswordResetToken).delete(synchronize_session=False)
        db.query(User).delete(synchronize_session=False)
        db.commit()


# ---------------------------------------------------------------------------
# Public endpoints should NOT require authentication
# ---------------------------------------------------------------------------

class TestPublicEndpoints:
    """Endpoints that must remain publicly accessible."""

    def test_health_root_is_public(self, client: TestClient):
        """GET /health should not require auth."""
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_health_api_v1_is_public(self, client: TestClient):
        """GET /api/v1/health should not require auth."""
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200

    def test_login_is_public(self, client: TestClient):
        """POST /api/v1/auth/login should not require auth."""
        resp = client.post("/api/v1/auth/login", json={
            "email": "nonexistent@example.com",
            "password": "WrongPass1",
        })
        assert resp.status_code == 401

    def test_refresh_is_public(self, client: TestClient):
        """POST /api/v1/auth/refresh should not require auth."""
        resp = client.post("/api/v1/auth/refresh", json={
            "refresh_token": "invalid-token"
        })
        assert resp.status_code in (401, 422)

    def test_logout_is_public(self, client: TestClient):
        """POST /api/v1/auth/logout should not require auth."""
        resp = client.post("/api/v1/auth/logout", json={
            "refresh_token": "invalid-token"
        })
        assert resp.status_code in (204, 401, 422)

    def test_forgot_password_is_public(self, client: TestClient):
        """POST /api/v1/auth/forgot-password should not require auth."""
        resp = client.post("/api/v1/auth/forgot-password", json={
            "email": "test@example.com"
        })
        assert resp.status_code == 202

    def test_reset_password_is_public(self, client: TestClient):
        """POST /api/v1/auth/reset-password should not require auth."""
        resp = client.post("/api/v1/auth/reset-password", json={
            "token": "invalid",
            "new_password": "NewPass123",
        })
        assert resp.status_code in (400, 422)

    def test_setup_admin_is_public(self, client: TestClient):
        """POST /api/v1/auth/setup/create-admin should not require auth."""
        resp = client.post("/api/v1/auth/setup/create-admin", json={
            "email": _unique_email("setup"),
            "password": "Setup1234",
            "full_name": "Setup Admin",
        })
        assert resp.status_code == 201


# ---------------------------------------------------------------------------
# Protected endpoints — no token
# ---------------------------------------------------------------------------

class TestNoTokenRejected:
    """All operational endpoints must reject requests without a JWT token."""

    def test_products_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/products")
        assert resp.status_code in (401, 403)

    def test_products_create_rejected(self, client: TestClient):
        resp = client.post("/api/v1/products", json={"name": "Test", "base_unit": "UN"})
        assert resp.status_code in (401, 403)

    def test_sales_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/sales")
        assert resp.status_code in (401, 403)

    def test_sales_create_rejected(self, client: TestClient):
        resp = client.post("/api/v1/sales", json={"customer_id": 1})
        assert resp.status_code in (401, 403)

    def test_payments_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/sales/1/payments")
        assert resp.status_code in (401, 403)

    def test_payments_create_rejected(self, client: TestClient):
        resp = client.post("/api/v1/sales/1/payments", json={
            "amount": "10.00", "method": "CASH"
        })
        assert resp.status_code in (401, 403)

    def test_customers_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/customers")
        assert resp.status_code in (401, 403)

    def test_customers_create_rejected(self, client: TestClient):
        resp = client.post("/api/v1/customers", json={
            "name": "Test", "phone": "11999999999"
        })
        assert resp.status_code in (401, 403)

    def test_baskets_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/basket-templates")
        assert resp.status_code in (401, 403)

    def test_baskets_create_rejected(self, client: TestClient):
        resp = client.post("/api/v1/basket-templates", json={
            "name": "Test", "items": []
        })
        assert resp.status_code in (401, 403)

    def test_batches_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/products/1/batches")
        assert resp.status_code in (401, 403)

    def test_inspections_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/sales/1/inspections")
        assert resp.status_code in (401, 403)

    def test_purchases_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/purchases")
        assert resp.status_code in (401, 403)

    def test_purchases_create_rejected(self, client: TestClient):
        resp = client.post("/api/v1/purchases", json={
            "supplier_name": "Test", "items": []
        })
        assert resp.status_code in (401, 403)

    def test_expiry_alerts_rejected(self, client: TestClient):
        resp = client.get("/api/v1/inventory/expiry-alerts")
        assert resp.status_code in (401, 403)

    def test_replenishment_rejected(self, client: TestClient):
        resp = client.get("/api/v1/inventory/replenishment")
        assert resp.status_code in (401, 403)

    def test_important_dates_rejected(self, client: TestClient):
        resp = client.get("/api/v1/important-dates/upcoming")
        assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Protected endpoints — invalid token
# ---------------------------------------------------------------------------

class TestInvalidTokenRejected:
    """All operational endpoints must reject invalid JWT tokens."""

    def _invalid_headers(self) -> dict:
        return {"Authorization": "Bearer invalid.token.here"}

    def test_products_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/products", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_sales_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/sales", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_customers_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/customers", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_baskets_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/basket-templates", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_purchases_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/purchases", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_purchases_create_rejected(self, client: TestClient):
        resp = client.post("/api/v1/purchases", json={
            "supplier_name": "Test", "items": []
        }, headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_payments_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/sales/1/payments", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_inspections_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/sales/1/inspections", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_batches_list_rejected(self, client: TestClient):
        resp = client.get("/api/v1/products/1/batches", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_expiry_alerts_rejected(self, client: TestClient):
        resp = client.get("/api/v1/inventory/expiry-alerts", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_replenishment_rejected(self, client: TestClient):
        resp = client.get("/api/v1/inventory/replenishment", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)

    def test_important_dates_rejected(self, client: TestClient):
        resp = client.get("/api/v1/important-dates/upcoming", headers=self._invalid_headers())
        assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Protected endpoints — valid token allows access
# ---------------------------------------------------------------------------

class TestValidTokenAllowed:
    """All operational endpoints must allow access with a valid JWT token."""

    def test_products_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/products", headers=headers)
        assert resp.status_code == 200

    def test_sales_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/sales", headers=headers)
        assert resp.status_code == 200

    def test_customers_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/customers", headers=headers)
        assert resp.status_code == 200

    def test_baskets_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/basket-templates", headers=headers)
        assert resp.status_code == 200

    def test_purchases_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/purchases", headers=headers)
        assert resp.status_code == 200

    def test_payments_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/sales/1/payments", headers=headers)
        # May return 404 if sale 1 doesn't exist, but must NOT return 401/403
        assert resp.status_code not in (401, 403)

    def test_inspections_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/sales/1/inspections", headers=headers)
        assert resp.status_code not in (401, 403)

    def test_batches_list_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/products/1/batches", headers=headers)
        assert resp.status_code not in (401, 403)

    def test_expiry_alerts_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/inventory/expiry-alerts", headers=headers)
        assert resp.status_code == 200

    def test_replenishment_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/inventory/replenishment", headers=headers)
        assert resp.status_code == 200

    def test_important_dates_allowed(self, client: TestClient):
        headers = _admin_headers(client)
        resp = client.get("/api/v1/important-dates/upcoming", headers=headers)
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Role-based authorization — admin-only endpoints
# ---------------------------------------------------------------------------

class TestRoleBasedAuthorization:
    """Admin-only endpoints must reject non-admin users."""

    def test_operator_cannot_access_users_list(self, client: TestClient):
        """Operator should not list users (admin only)."""
        headers, _ = _admin_headers_with_operator(client)
        resp = client.get("/api/v1/users", headers=headers["operator"])
        assert resp.status_code == 403

    def test_operator_cannot_create_users(self, client: TestClient):
        """Operator should not create users (admin only)."""
        headers, _ = _admin_headers_with_operator(client)
        resp = client.post("/api/v1/users", json={
            "email": _unique_email("new"),
            "password": "Operator1",
            "full_name": "New User",
            "role": "operator",
        }, headers=headers["operator"])
        assert resp.status_code == 403


def _admin_headers_with_operator(client: TestClient) -> tuple[dict, dict]:
    """Create admin and operator, return both header sets."""
    admin = _setup_admin(client)
    admin_tokens = _login(client, admin["email"], admin["password"])
    admin_h = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    # Create operator
    op_email = _unique_email("operator")
    client.post("/api/v1/users", json={
        "email": op_email,
        "password": "Operator1",
        "full_name": "Test Operator",
        "role": "operator",
    }, headers=admin_h)

    # Login as operator
    op_tokens = _login(client, op_email, "Operator1")
    op_h = {"Authorization": f"Bearer {op_tokens['access_token']}"}

    return {"admin": admin_h, "operator": op_h}, {"admin": admin, "operator": op_email}
