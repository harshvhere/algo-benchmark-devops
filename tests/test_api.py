import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_list_algorithms():
    response = client.get("/algorithms")
    assert response.status_code == 200
    assert "bubble" in response.json()
    assert "quick" in response.json()

def test_algorithm_metadata():
    response = client.get("/algorithms/metadata")
    assert response.status_code == 200
    assert "bubble" in response.json()
    assert response.json()["bubble"]["stable"] is True
