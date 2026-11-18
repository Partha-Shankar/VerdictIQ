"""The rate-limit key must be the real client, not the shared proxy in front of the API."""

from starlette.requests import Request

from app.main import client_key


def _request(headers: dict[str, str], peer: str = "10.0.0.1") -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
        "client": (peer, 12345),
    }
    return Request(scope)


def test_uses_first_forwarded_for_entry():
    assert client_key(_request({"X-Forwarded-For": "203.0.113.7, 172.70.1.1, 10.1.2.3"})) == "203.0.113.7"


def test_distinct_clients_behind_same_proxy_get_distinct_keys():
    a = client_key(_request({"X-Forwarded-For": "203.0.113.7"}, peer="10.0.0.1"))
    b = client_key(_request({"X-Forwarded-For": "198.51.100.9"}, peer="10.0.0.1"))
    assert a != b


def test_falls_back_to_socket_peer_without_header():
    assert client_key(_request({}, peer="127.0.0.1")) == "127.0.0.1"
