import pytest

def test_cors_preflight_headers(client):
    """Verify OPTIONS preflight request returns correct CORS headers for custom context headers."""
    headers = {
        "Origin": "http://localhost:5174",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization,content-type,x-tenant-id,x-outlet-id,x-staff-token",
    }
    response = client.options("/api/admin/orders", headers=headers)
    assert response.status_code in (200, 204)
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:5174"
    assert response.headers.get("Access-Control-Allow-Credentials") == "true"
    allow_headers = response.headers.get("Access-Control-Allow-Headers", "").lower()
    assert "authorization" in allow_headers
    assert "x-tenant-id" in allow_headers
    assert "x-outlet-id" in allow_headers
    assert "x-staff-token" in allow_headers

def test_cors_methods_allowed(client):
    """Verify OPTIONS preflight allows GET, POST, PUT, PATCH, DELETE."""
    headers = {
        "Origin": "http://localhost:5174",
        "Access-Control-Request-Method": "PUT",
    }
    response = client.options("/api/v1/enterprise/organization", headers=headers)
    assert response.status_code in (200, 204)
    allow_methods = response.headers.get("Access-Control-Allow-Methods", "")
    for method in ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]:
        assert method in allow_methods

def test_cors_no_wildcard_with_credentials(client):
    """Verify Access-Control-Allow-Origin is never wildcard '*' when credentials are sent."""
    headers = {
        "Origin": "http://localhost:5174",
    }
    response = client.get("/api/health", headers=headers)
    assert response.headers.get("Access-Control-Allow-Origin") != "*"
