"""Tests for the stalwart template (mail server: single-entry X-Forwarded-For, unbuffered)."""

import pytest

from nginx_set_conf.templates.all_templates import TEMPLATES
from nginx_set_conf.utils import execute_commands
from nginx_set_conf.validators import ValidationError, validate_all_inputs

MAP_BLOCK = "map $http_upgrade $connection_upgrade {\n  default upgrade;\n  '' close;\n}"


def _render(tmp_path, domain="mail.example.com", **overrides):
    kwargs = {
        "config_template": "stalwart",
        "domain": domain,
        "ip": "192.0.2.10",
        "cert_name": domain,
        "cert_key": "/etc/ssl/test.key",  # own cert pair: no certbot run
        "port": "8080",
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


class TestStalwartTemplate:
    def test_forwarded_for_has_exactly_one_entry(self, tmp_path):
        content = _render(tmp_path)
        assert "proxy_set_header X-Forwarded-For $remote_addr;" in content
        assert "$proxy_add_x_forwarded_for" not in content

    def test_no_buffering(self, tmp_path):
        content = _render(tmp_path)
        assert "proxy_buffering off;" in content
        assert "proxy_request_buffering off;" in content

    def test_no_upload_limit_at_proxy(self, tmp_path):
        assert "client_max_body_size 0;" in _render(tmp_path)

    def test_no_basic_auth(self, tmp_path):
        assert "auth_basic" not in _render(tmp_path)

    def test_auth_file_is_ignored_with_warning(self, tmp_path, capsys, caplog):
        # The template has no #authentication marker; an auth_file must not
        # inject credentials in front of mail clients. The operator is warned.
        content = _render(tmp_path, auth_file="/etc/nginx/authfile")
        assert "auth_basic" not in content
        assert "WARNING: auth_file ignored" in capsys.readouterr().err
        assert "has no #authentication marker" in caplog.text
        assert "Set auth file" not in caplog.text

    def test_proxies_to_backend_port(self, tmp_path):
        assert "proxy_pass http://127.0.0.1:8080;" in _render(tmp_path, backend_ip="127.0.0.1")

    def test_listen_lines_are_ip_bound(self, tmp_path):
        content = _render(tmp_path)
        listens = [ln.strip() for ln in content.splitlines() if ln.strip().startswith("listen ")]
        assert listens == ["listen 192.0.2.10:80;", "listen 192.0.2.10:443 ssl;"]

    def test_connection_upgrade_map_matches_other_templates(self):
        assert MAP_BLOCK in TEMPLATES["stalwart"]
        assert MAP_BLOCK in TEMPLATES["n8n"]

    def test_http3_is_rejected(self):
        with pytest.raises(ValidationError, match="enable_http3"):
            validate_all_inputs(
                config_template="stalwart",
                domain="mail.example.com",
                ip="192.0.2.10",
                port="8080",
                cert_name="mail.example.com",
                redirect_domain="",
                enable_http3=True,
            )
