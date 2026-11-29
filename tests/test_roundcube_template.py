"""Tests for the roundcube template (webmail behind the host nginx)."""

from nginx_set_conf.templates.all_templates import TEMPLATES
from nginx_set_conf.utils import execute_commands

MAP_BLOCK = "map $http_upgrade $connection_upgrade {\n  default upgrade;\n  '' close;\n}"


def _render(tmp_path, domain="webmail.example.com", **overrides):
    kwargs = {
        "config_template": "roundcube",
        "domain": domain,
        "ip": "192.0.2.10",
        "cert_name": domain,
        "cert_key": "/etc/ssl/test.key",  # own cert pair: no certbot run
        "port": "8081",
        "pollport": "",
        "redirect_domain": "",
        "auth_file": "",
        "allowed_ips": "",
        "target_path": str(tmp_path),
        "dry_run": False,
    }
    kwargs.update(overrides)
    assert execute_commands(**kwargs) is True
    return (tmp_path / f"{domain}.conf").read_text()


class TestRoundcubeTemplate:
    def test_body_size_covers_attachments(self, tmp_path):
        assert "client_max_body_size 32M;" in _render(tmp_path)

    def test_forwarded_headers_present(self, tmp_path):
        content = _render(tmp_path)
        assert "proxy_pass http://127.0.0.1:8081;" in content
        for header in (
            "proxy_set_header Host $host;",
            "proxy_set_header X-Real-IP $remote_addr;",
            "proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
            "proxy_set_header X-Forwarded-Proto $scheme;",
            "proxy_set_header X-Forwarded-Port $server_port;",
        ):
            assert header in content

    def test_no_websocket_headers(self, tmp_path):
        content = _render(tmp_path)
        assert "proxy_set_header Upgrade" not in content
        assert "proxy_set_header Connection" not in content

    def test_proxy_timeouts(self, tmp_path):
        content = _render(tmp_path)
        assert "proxy_connect_timeout 60s;" in content
        assert "proxy_read_timeout 300s;" in content

    def test_auth_file_fills_marker(self, tmp_path):
        content = _render(tmp_path, auth_file="/etc/nginx/.htpasswd")
        assert "auth_basic_user_file  /etc/nginx/.htpasswd;" in content
        assert content.count("auth_basic       ") == 1

    def test_no_auth_without_auth_file(self, tmp_path):
        assert "auth_basic" not in _render(tmp_path)

    def test_listen_lines_are_ip_bound(self, tmp_path):
        content = _render(tmp_path)
        listens = [ln.strip() for ln in content.splitlines() if ln.strip().startswith("listen ")]
        assert listens == ["listen 192.0.2.10:80;", "listen 192.0.2.10:443 ssl;"]

    def test_connection_upgrade_map_matches_n8n(self):
        assert MAP_BLOCK in TEMPLATES["roundcube"]
        assert MAP_BLOCK in TEMPLATES["n8n"]

    def test_robots_disallow_kept(self, tmp_path):
        assert "location = /robots.txt" in _render(tmp_path)

    def test_http3_is_supported(self, tmp_path, monkeypatch):
        monkeypatch.setattr("nginx_set_conf.utils.get_nginx_version", lambda: (1, 27, 0))
        content = _render(tmp_path, enable_http3=True)
        assert "listen 192.0.2.10:443 quic" in content
        assert "http3 on;" in content
