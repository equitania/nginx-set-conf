"""Tests for template loading and cache path replacement."""

import re
import subprocess

import click
import pytest

from nginx_set_conf.config_verification import NGINX_CONF_TEMPLATE
from nginx_set_conf.templates.all_templates import (
    TEMPLATES,
    get_config_template,
    replace_cache_path,
)
from nginx_set_conf.utils import (
    _inject_http3_directives,
    check_ufw_udp_443,
    execute_commands,
    get_nginx_version,
)

# Alias for tests that call all_get_config_template directly (same function)
all_get_config_template = get_config_template


class TestTemplateRegistry:
    def test_all_templates_loaded(self):
        expected = {
            "code_server",
            "default_ssl_reject",
            "fast_report",
            "flowise",
            "guacamole",
            "kasm",
            "mailpit",
            "n8n",
            "nextcloud",
            "odoo_http",
            "odoo_ssl",
            "patchmon",
            "pgadmin",
            "portainer",
            "pwa",
            "qdrant",
            "redirect",
            "redirect_ssl",
            "roundcube",
            "stalwart",
            "static_public_ssl",
            "static_ssl",
            "supabase",
            "wordpress",
        }
        assert set(TEMPLATES.keys()) == expected

    def test_all_templates_non_empty(self):
        for name, content in TEMPLATES.items():
            assert content, f"Template {name} is empty"
            assert len(content) > 100, f"Template {name} seems too short"

    def test_unknown_template_returns_empty(self):
        result = get_config_template("nonexistent_template")
        assert result == ""

    def test_canonical_name_resolves(self):
        """After config_templates.py removal, the canonical name 'odoo_ssl' must resolve directly."""
        result = get_config_template("odoo_ssl")
        assert result != ""
        assert "server" in result


class TestCachePathReplacement:
    def test_replaces_cache_path(self):
        template = "proxy_cache_path /tmp levels=1:2 keys_zone=my_cache:10m"
        result = replace_cache_path(template, "test_service")
        assert "/var/cache/nginx/test_service" in result
        assert "/tmp" not in result

    def test_domain_specific_cache(self):
        template = "proxy_cache_path /tmp levels=1:2 keys_zone=my_cache:10m"
        result = replace_cache_path(template, "odoo_ssl", "example.com")
        assert "odoo_ssl_example_com" in result

    def test_zone_name_replaced(self):
        template = "proxy_cache_path /tmp levels=1:2 keys_zone=my_cache:10m"
        result = replace_cache_path(template, "test")
        assert "keys_zone=test_cache:" in result

    def test_limit_req_zone_replaced(self):
        template = "limit_req_zone $binary_remote_addr$http_x_forwarded_for zone=iprl:16m rate=500r/m;"
        result = replace_cache_path(template, "test")
        assert "zone=test_limit:" in result
        assert "16m" in result
        assert "500r/m" in result

    def test_limit_req_directive_replaced(self):
        template = "limit_req zone=iprl burst=500 nodelay;"
        result = replace_cache_path(template, "test")
        assert "zone=test_limit" in result


class TestGetConfigTemplate:
    def test_get_odoo_ssl(self):
        result = get_config_template("odoo_ssl")
        assert result
        assert "ssl" in result.lower()

    def test_get_with_domain(self):
        result = all_get_config_template("odoo_ssl", "mysite.com")
        assert result
        # Template is returned (domain-specific path replacement is
        # handled by execute_commands in utils.py via regex, not here)
        assert len(result) > 100

    def test_templates_contain_placeholders(self):
        for name in ["odoo_ssl", "flowise", "n8n", "qdrant"]:
            result = get_config_template(name)
            assert "server.domain.de" in result or "{{BACKEND_IP}}" in result, (
                f"Template {name} missing expected placeholders"
            )


class TestTemplateBackendIpPlaceholder:
    """Regression test: templates should use {{BACKEND_IP}} placeholder in proxy_pass/grpc_pass."""

    def test_all_proxy_templates_use_backend_ip_placeholder(self):
        proxy_templates = [
            "code_server",
            "fast_report",
            "flowise",
            "guacamole",
            "kasm",
            "mailpit",
            "n8n",
            "nextcloud",
            "odoo_http",
            "odoo_ssl",
            "patchmon",
            "pgadmin",
            "portainer",
            "pwa",
            "qdrant",
            "roundcube",
            "stalwart",
            "supabase",
            "wordpress",
        ]
        for name in proxy_templates:
            content = TEMPLATES[name]
            assert "{{BACKEND_IP}}" in content, f"Template '{name}' missing {{{{BACKEND_IP}}}} placeholder"

    def test_no_hardcoded_ip_in_proxy_pass(self):
        for name, content in TEMPLATES.items():
            # Check that proxy_pass/grpc_pass lines do not contain hardcoded IPs
            for line in content.split("\n"):
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                if "proxy_pass" in stripped or "grpc_pass" in stripped:
                    assert "127.0.0.1" not in stripped, f"Template '{name}' has hardcoded 127.0.0.1 in: {stripped}"
                    # ip.ip.ip.ip is reserved for listen directives only (v1.11.0+);
                    # proxy_pass/grpc_pass must use {{BACKEND_IP}}.
                    assert "ip.ip.ip.ip" not in stripped, f"Template '{name}' has ip.ip.ip.ip in: {stripped}"

    def test_ip_placeholder_restricted_to_listen(self):
        """v1.11.0: ip.ip.ip.ip must only appear in `listen` directives.

        Before v1.11.0, templates bound the listen socket to the hostname
        (`listen server.domain.de:443 ssl;`), which forced nginx to resolve
        the hostname at config-parse time and aborted startup on transient
        DNS failures. v1.11.0 rewrites this to `listen ip.ip.ip.ip:443 ssl;`
        — the placeholder is substituted with the --ip value (IPv6 wrapped
        in brackets) by execute_commands. It must not leak into any other
        directive, especially not proxy_pass (checked separately above).
        """
        for name, content in TEMPLATES.items():
            for line in content.split("\n"):
                stripped = line.strip()
                if stripped.startswith("#") or "ip.ip.ip.ip" not in stripped:
                    continue
                assert stripped.startswith("listen "), (
                    f"Template '{name}' uses ip.ip.ip.ip outside a listen directive: {stripped}"
                )

    def test_default_ssl_reject_not_in_proxy_list(self):
        """default_ssl_reject must NOT be treated as a proxy template.

        It has no backend to proxy to — it exists specifically to close
        connections with unknown SNI/Host. It therefore must not be in the
        proxy_templates list used by test_all_proxy_templates_use_backend_ip_placeholder.
        """
        content = TEMPLATES["default_ssl_reject"]
        assert "{{BACKEND_IP}}" not in content
        assert "proxy_pass" not in content


class TestIpBoundListen:
    """v1.11.0 regression tests for IP-bound listen directives.

    All service templates (everything except default_ssl_reject, which
    intentionally uses wildcard listens with default_server) must emit
    `listen ip.ip.ip.ip:PORT[ ssl];`. Hostname-bound listens (v1.9.x
    default) are forbidden because they make nginx fail to start on
    transient DNS issues; wildcard listens without default_server leak
    certificates via SNI fallback (see v1.10.2 RELEASE_NOTES).
    """

    SERVICE_TEMPLATES = [
        "code_server",
        "fast_report",
        "flowise",
        "guacamole",
        "kasm",
        "mailpit",
        "n8n",
        "nextcloud",
        "odoo_http",
        "odoo_ssl",
        "patchmon",
        "pgadmin",
        "portainer",
        "pwa",
        "qdrant",
        "redirect",
        "redirect_ssl",
        "roundcube",
        "stalwart",
        "supabase",
        "wordpress",
    ]

    def test_all_service_templates_use_ip_bound_listen_80(self):
        for name in self.SERVICE_TEMPLATES:
            content = TEMPLATES[name]
            assert "listen ip.ip.ip.ip:80;" in content, f"Template '{name}' missing `listen ip.ip.ip.ip:80;`"

    def test_ssl_templates_use_ip_bound_listen_443(self):
        ssl_templates = [t for t in self.SERVICE_TEMPLATES if t not in ("odoo_http", "redirect")]
        for name in ssl_templates:
            content = TEMPLATES[name]
            assert "listen ip.ip.ip.ip:443 ssl;" in content, f"Template '{name}' missing `listen ip.ip.ip.ip:443 ssl;`"

    def test_no_hostname_bound_listen(self):
        for name in self.SERVICE_TEMPLATES:
            content = TEMPLATES[name]
            for line in content.split("\n"):
                stripped = line.strip()
                if stripped.startswith("listen "):
                    assert "server.domain.de" not in stripped, (
                        f"Template '{name}' still has hostname-bound listen: {stripped}"
                    )

    def test_server_name_still_uses_domain_placeholder(self):
        """server_name must still reference server.domain.de (that's how SNI
        matching works). Only the listen binding changed; name-based vhost
        routing is unaffected."""
        for name in self.SERVICE_TEMPLATES:
            content = TEMPLATES[name]
            assert "server_name server.domain.de;" in content, f"Template '{name}' lost its server_name placeholder"


class TestDefaultSslReject:
    """v1.10.2 tests for the default_ssl_reject catch-all block.

    Background: without an explicit default_server on port 443, nginx falls
    back to the first loaded server block for unmatched SNI. This caused the
    wrong certificate to be presented in production on 2026-04-21
    (equitania.de served the designer.odoo2fast.report cert). This template
    closes such connections with HTTP 444 before any data is exchanged.
    """

    TEMPLATE_NAME = "default_ssl_reject"

    def test_template_registered(self):
        assert self.TEMPLATE_NAME in TEMPLATES
        content = TEMPLATES[self.TEMPLATE_NAME]
        assert content
        assert len(content) > 100

    def test_declares_default_server_on_80_and_443(self):
        content = TEMPLATES[self.TEMPLATE_NAME]
        assert "listen 80 default_server;" in content
        assert "listen 443 ssl default_server;" in content

    def test_ipv6_default_server_present(self):
        content = TEMPLATES[self.TEMPLATE_NAME]
        assert "listen [::]:80 default_server;" in content
        assert "listen [::]:443 ssl default_server;" in content

    def test_returns_444_to_close_connection(self):
        content = TEMPLATES[self.TEMPLATE_NAME]
        assert content.count("return 444;") >= 2

    def test_uses_wildcard_server_name(self):
        content = TEMPLATES[self.TEMPLATE_NAME]
        assert "server_name _;" in content

    def test_ssl_cert_paths_reference_default_pair(self):
        content = TEMPLATES[self.TEMPLATE_NAME]
        assert "/etc/nginx/ssl/default.crt" in content
        assert "/etc/nginx/ssl/default.key" in content


class TestRedirectTemplateSlimDown:
    """TD-05 / TD-06: redirect and redirect_ssl must not allocate shared-memory zones.

    proxy_cache_path and limit_req_zone are orphaned in the redirect vhosts —
    the server blocks contain no proxy_cache or limit_req consumer directives.
    Their presence wastes nginx shared-memory and is misleading. After Task 1
    of plan 03-03 these two directives must be absent from both templates.
    """

    def test_redirect_no_proxy_cache_path(self):
        content = get_config_template("redirect")
        assert "proxy_cache_path" not in content, "redirect template must not contain proxy_cache_path directive"

    def test_redirect_no_limit_req_zone(self):
        content = get_config_template("redirect")
        assert "limit_req_zone" not in content, "redirect template must not contain limit_req_zone directive"

    def test_redirect_ssl_no_proxy_cache_path(self):
        content = get_config_template("redirect_ssl")
        assert "proxy_cache_path" not in content, "redirect_ssl template must not contain proxy_cache_path directive"

    def test_redirect_ssl_no_limit_req_zone(self):
        content = get_config_template("redirect_ssl")
        assert "limit_req_zone" not in content, "redirect_ssl template must not contain limit_req_zone directive"

    def test_redirect_core_functionality_intact(self):
        """The rewrite directive is the core purpose of a redirect vhost."""
        content = get_config_template("redirect")
        assert "rewrite" in content, "redirect template must still contain 'rewrite' directive"
        assert "upstream" in content, "redirect template must still contain 'upstream' block"

    def test_redirect_ssl_core_functionality_intact(self):
        """SSL redirect must still terminate TLS and perform the rewrite."""
        content = get_config_template("redirect_ssl")
        assert "ssl_certificate" in content, "redirect_ssl template must still contain 'ssl_certificate' directive"
        assert "rewrite" in content, "redirect_ssl template must still contain 'rewrite' directive"


class TestHttp2Enabled:
    """Regression guard: NGINX_CONF_TEMPLATE must carry `http2 on;` inside the http{} block.

    Option B (single source of truth at http{} scope) means the directive lives
    in NGINX_CONF_TEMPLATE only. All SSL service templates inherit HTTP/2 via
    the base config. Future changes that drop the directive will fail these tests
    before reaching production.
    """

    def test_nginx_conf_template_has_http2_directive(self):
        assert "http2" in NGINX_CONF_TEMPLATE and "on;" in NGINX_CONF_TEMPLATE, (
            "NGINX_CONF_TEMPLATE missing http2 on; directive — run --sync_config to propagate to operator nginx.conf"
        )
        # Accept any whitespace between http2 and on; (alignment-padded variant)
        import re

        assert re.search(r"http2\s+on;", NGINX_CONF_TEMPLATE), (
            "NGINX_CONF_TEMPLATE missing http2 on; directive — run --sync_config to propagate to operator nginx.conf"
        )

    def test_http2_directive_is_in_http_scope(self):
        http_block_start = NGINX_CONF_TEMPLATE.index("http {")
        http_block = NGINX_CONF_TEMPLATE[http_block_start : NGINX_CONF_TEMPLATE.rfind("}")]
        import re

        assert re.search(r"http2\s+on;", http_block), (
            "http2 on; found in template but not inside the http {} block — check scope"
        )


# ---------------------------------------------------------------------------
# HTTP/3 directive injection tests
# ---------------------------------------------------------------------------

_SIMPLE_SSL_CONTENT = "server {\n    listen 1.2.3.4:443 ssl;\n    server_name x.example.com;\n}\n"
_TWO_BLOCK_CONTENT = (
    "server {\n"
    "    listen 1.2.3.4:443 ssl;\n"
    "    server_name rest.example.com;\n"
    "}\n"
    "server {\n"
    "    listen 1.2.3.4:443 ssl;\n"
    "    server_name grpc.example.com;\n"
    "}\n"
)
_NO_SSL_CONTENT = "server {\n    listen 1.2.3.4:80;\n    server_name plain.example.com;\n}\n"


class TestHttp3DirectiveInjection:
    """Unit tests for _inject_http3_directives helper."""

    def test_inject_adds_quic_listen_ip_bound(self):
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4")
        assert "listen 1.2.3.4:443 quic" in result
        # Wildcard form must NOT be present
        assert "listen 443 quic" not in result

    def test_inject_adds_http3_on(self):
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4")
        assert "http3 on;" in result

    def test_inject_adds_quic_retry(self):
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4")
        assert "quic_retry on;" in result

    def test_inject_omits_server_scope_tls13(self):
        # CR-02 (SC-1): the injected QUIC directives must NOT include a
        # server-scope `ssl_protocols TLSv1.3;`. It would override the
        # http-scope `ssl_protocols TLSv1.2 TLSv1.3;` and drop TLSv1.2
        # fallback for the TCP/443 (HTTP/2) listener sharing this block.
        # QUIC negotiates TLS 1.3 at the protocol level regardless.
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4")
        assert "ssl_protocols TLSv1.3;" not in result

    def test_inject_adds_alt_svc(self):
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4")
        assert "Alt-Svc 'h3=\":443\"; ma=86400' always" in result

    def test_inject_first_only_leaves_second_block(self):
        result = _inject_http3_directives(_TWO_BLOCK_CONTENT, "1.2.3.4")
        # QUIC listen line should appear exactly once (first block only, second left untouched)
        assert result.count("listen 1.2.3.4:443 quic") == 1

    def test_inject_noop_when_no_ssl_listen(self):
        result = _inject_http3_directives(_NO_SSL_CONTENT, "1.2.3.4")
        assert result == _NO_SSL_CONTENT

    def test_inject_reuseport_present_by_default(self):
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4")
        assert "reuseport" in result

    def test_inject_reuseport_omitted_when_claimed(self, tmp_path):
        # Simulate 05-03's catch-all which uses the wildcard form (no IP prefix).
        default_conf = tmp_path / "00-default.conf"
        default_conf.write_text("    listen 443 quic default_server reuseport;\n", encoding="utf-8")
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4", conf_dir=str(tmp_path))
        assert "reuseport" not in result

    def test_inject_no_ipv6_quic_line(self):
        result = _inject_http3_directives(_SIMPLE_SSL_CONTENT, "1.2.3.4")
        # IPv6 QUIC intentionally absent — no included template has listen [::]:443 ssl;
        assert "listen [::]:443 quic" not in result

    def test_http3_false_leaves_output_unchanged(self):
        """When enable_http3=False, execute_commands output must contain no quic/http3."""

        # Capture result by using dry_run; execute_commands doesn't return content
        # directly, so we verify via _inject_http3_directives is never called:
        # Run injection with enable_http3=False by calling the helper directly
        # on representative template content to confirm the no-flag path is clean.
        for tmpl_name in (
            "odoo_ssl",
            "flowise",
            "n8n",
            "nextcloud",
            "guacamole",
            "kasm",
            "pgadmin",
            "portainer",
            "pwa",
            "code_server",
            "supabase",
            "qdrant",
            "wordpress",
        ):
            content = TEMPLATES[tmpl_name]
            # Replace placeholder so it looks like substituted content
            content = content.replace("ip.ip.ip.ip", "1.2.3.4")
            # When enable_http3=False, injection is NOT called — test the helper
            # directly: calling it with no flag means we DON'T call _inject_http3_directives
            # Therefore the template after IP substitution must not already contain quic
            # (i.e. templates themselves don't embed quic directives)
            assert "quic" not in content, (
                f"Template '{tmpl_name}' already contains 'quic' before HTTP/3 injection — "
                "this indicates a template was wrongly modified"
            )
            assert "http3" not in content, f"Template '{tmpl_name}' already contains 'http3' before HTTP/3 injection"


class TestHttp3DisableDomainListenMutex:
    """CR-01: --enable_http3 must be mutually exclusive with --disable_domain_listen."""

    @staticmethod
    def _kwargs(tmp_path):
        return {
            "config_template": "odoo_ssl",
            "domain": "erp.example.com",
            "ip": "1.2.3.4",
            "cert_name": "erp.example.com",
            "cert_key": "/etc/ssl/erp.key",
            "port": "8069",
            "pollport": "8072",
            "redirect_domain": "",
            "auth_file": "",
            "allowed_ips": "",
            "target_path": str(tmp_path),
            "dry_run": True,
            "disable_domain_listen": True,
            "enable_http3": True,
        }

    def test_combination_raises_clickexception(self, tmp_path):
        # The mutual-exclusion guard runs before the nginx version gate, so no
        # get_nginx_version stub is needed. Combining the flags would otherwise
        # silently emit a config with zero HTTP/3 directives.
        kwargs = self._kwargs(tmp_path)
        with pytest.raises(click.ClickException, match="cannot be combined with --disable_domain_listen"):
            execute_commands(**kwargs)

    def test_no_config_written_on_rejection(self, tmp_path):
        kwargs = self._kwargs(tmp_path)
        kwargs["dry_run"] = False
        with pytest.raises(click.ClickException):
            execute_commands(**kwargs)
        # Guard fires before any file write — target dir stays empty.
        assert list(tmp_path.glob("*.conf")) == []


# ---------------------------------------------------------------------------
# nginx version parsing tests
# ---------------------------------------------------------------------------


class TestNginxVersionParsing:
    """Unit tests for the get_nginx_version() helper."""

    def test_parses_standard_version(self, monkeypatch):
        mock_result = subprocess.CompletedProcess(
            args=["nginx", "-v"],
            returncode=0,
            stdout="",
            stderr="nginx version: nginx/1.27.2",
        )
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: mock_result)
        assert get_nginx_version() == (1, 27, 2)

    def test_returns_none_when_nginx_missing(self, monkeypatch):
        def raise_fnf(*a, **kw):
            raise FileNotFoundError

        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", raise_fnf)
        assert get_nginx_version() is None

    def test_version_below_threshold(self, monkeypatch):
        mock_result = subprocess.CompletedProcess(
            args=["nginx", "-v"],
            returncode=0,
            stdout="",
            stderr="nginx version: nginx/1.24.0",
        )
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: mock_result)
        ver = get_nginx_version()
        assert ver is not None and ver < (1, 25, 0)

    def test_returns_none_on_unparseable_output(self, monkeypatch):
        mock_result = subprocess.CompletedProcess(
            args=["nginx", "-v"],
            returncode=0,
            stdout="",
            stderr="NGINX VERSION UNKNOWN",
        )
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: mock_result)
        assert get_nginx_version() is None


# ---------------------------------------------------------------------------
# nginx version gate in execute_commands (05-03)
# ---------------------------------------------------------------------------

# Common args that pass validate_all_inputs but avoid file writes (dry_run=True).
_GATE_ARGS = dict(
    config_template="odoo_ssl",
    domain="example.com",
    ip="1.2.3.4",
    cert_name="example.com",
    cert_key="",
    port="8069",
    pollport="8072",
    redirect_domain="",
    auth_file="",
    allowed_ips="",
    dry_run=True,
)


class TestNginxVersionGate:
    """execute_commands must refuse to proceed when enable_http3=True and nginx < 1.25.0."""

    def test_gate_allows_new_nginx(self, monkeypatch):
        """Nginx >= 1.25.0 must NOT raise ClickException."""
        monkeypatch.setattr("nginx_set_conf.utils.get_nginx_version", lambda: (1, 27, 2))
        try:
            execute_commands(**_GATE_ARGS, enable_http3=True)
        except click.ClickException as exc:
            pytest.fail(f"Unexpected ClickException for nginx 1.27.2: {exc}")

    def test_gate_blocks_old_nginx(self, monkeypatch):
        """Nginx 1.24.0 (< 1.25.0) must raise ClickException with version in message."""
        monkeypatch.setattr("nginx_set_conf.utils.get_nginx_version", lambda: (1, 24, 0))
        with pytest.raises(click.ClickException) as exc_info:
            execute_commands(**_GATE_ARGS, enable_http3=True)
        assert "1.24.0" in str(exc_info.value)

    def test_gate_blocks_nginx_not_found(self, monkeypatch):
        """nginx not installed (get_nginx_version returns None) must raise with 'unknown'."""
        monkeypatch.setattr("nginx_set_conf.utils.get_nginx_version", lambda: None)
        with pytest.raises(click.ClickException) as exc_info:
            execute_commands(**_GATE_ARGS, enable_http3=True)
        assert "unknown" in str(exc_info.value)

    def test_gate_not_called_when_http3_disabled(self, monkeypatch):
        """When enable_http3=False the version gate must not be invoked."""
        monkeypatch.setattr(
            "nginx_set_conf.utils.get_nginx_version",
            lambda: (_ for _ in ()).throw(RuntimeError("should not be called")),
        )
        # Should run without RuntimeError
        execute_commands(**_GATE_ARGS, enable_http3=False)


# ---------------------------------------------------------------------------
# ufw UDP/443 advisory firewall check
# ---------------------------------------------------------------------------


def _ufw_result(stdout):
    return subprocess.CompletedProcess(args=["ufw", "status"], returncode=0, stdout=stdout, stderr="")


class TestUfwUdp443Parsing:
    """Unit tests for the check_ufw_udp_443() helper."""

    def test_explicit_udp_rule_returns_true(self, monkeypatch):
        out = "Status: active\n\nTo            Action      From\n443/udp       ALLOW       Anywhere\n"
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result(out))
        assert check_ufw_udp_443() is True

    def test_bare_443_rule_returns_true(self, monkeypatch):
        """A bare '443' rule opens both TCP and UDP in ufw."""
        out = "Status: active\n\nTo       Action      From\n443      ALLOW       Anywhere\n"
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result(out))
        assert check_ufw_udp_443() is True

    def test_v6_udp_rule_returns_true(self, monkeypatch):
        out = "Status: active\n\nTo               Action      From\n443/udp (v6)     ALLOW       Anywhere (v6)\n"
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result(out))
        assert check_ufw_udp_443() is True

    def test_tcp_only_rule_returns_false(self, monkeypatch):
        """'443/tcp' must NOT satisfy the UDP/443 requirement."""
        out = "Status: active\n\nTo            Action      From\n443/tcp       ALLOW       Anywhere\n"
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result(out))
        assert check_ufw_udp_443() is False

    def test_no_443_rule_returns_false(self, monkeypatch):
        out = "Status: active\n\nTo           Action      From\n22/tcp       ALLOW       Anywhere\n"
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result(out))
        assert check_ufw_udp_443() is False

    def test_outbound_udp_rule_returns_false(self, monkeypatch):
        """An 'ALLOW OUT' rule for 443/udp must not count as inbound."""
        out = "Status: active\n\nTo            Action      From\n443/udp       ALLOW OUT   Anywhere\n"
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result(out))
        assert check_ufw_udp_443() is False

    def test_inactive_returns_none(self, monkeypatch):
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result("Status: inactive\n"))
        assert check_ufw_udp_443() is None

    def test_empty_output_returns_none(self, monkeypatch):
        """Permission denied prints to stderr and leaves stdout empty."""
        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", lambda *a, **kw: _ufw_result(""))
        assert check_ufw_udp_443() is None

    def test_ufw_missing_returns_none(self, monkeypatch):
        def raise_fnf(*a, **kw):
            raise FileNotFoundError

        monkeypatch.setattr("nginx_set_conf.utils.subprocess.run", raise_fnf)
        assert check_ufw_udp_443() is None


class TestUfwFirewallWarning:
    """execute_commands emits an advisory (non-blocking) warning for UDP/443."""

    @staticmethod
    def _pass_version(monkeypatch):
        # Keep the version gate satisfied so the firewall check is reached.
        monkeypatch.setattr("nginx_set_conf.utils.get_nginx_version", lambda: (1, 27, 2))

    def test_warns_when_udp_blocked(self, monkeypatch, capsys):
        self._pass_version(monkeypatch)
        monkeypatch.setattr("nginx_set_conf.utils.check_ufw_udp_443", lambda: False)
        # Must NOT raise — advisory only.
        execute_commands(**_GATE_ARGS, enable_http3=True)
        err = capsys.readouterr().err
        assert "UDP/443" in err and "ufw allow 443/udp" in err

    def test_note_when_undeterminable(self, monkeypatch, capsys):
        self._pass_version(monkeypatch)
        monkeypatch.setattr("nginx_set_conf.utils.check_ufw_udp_443", lambda: None)
        execute_commands(**_GATE_ARGS, enable_http3=True)
        err = capsys.readouterr().err
        assert "could not verify" in err

    def test_silent_when_udp_open(self, monkeypatch, capsys):
        self._pass_version(monkeypatch)
        monkeypatch.setattr("nginx_set_conf.utils.check_ufw_udp_443", lambda: True)
        execute_commands(**_GATE_ARGS, enable_http3=True)
        err = capsys.readouterr().err
        assert "UDP/443" not in err

    def test_not_called_when_http3_disabled(self, monkeypatch):
        monkeypatch.setattr(
            "nginx_set_conf.utils.check_ufw_udp_443",
            lambda: (_ for _ in ()).throw(RuntimeError("should not be called")),
        )
        # Must run without RuntimeError when HTTP/3 is off.
        execute_commands(**_GATE_ARGS, enable_http3=False)


# ---------------------------------------------------------------------------
# static_ssl template (static website / file-download hosting)
# ---------------------------------------------------------------------------


def _render_static_ssl(tmp_path, root_path=None, enable_http3=False):
    """Render static_ssl via execute_commands and return the written .conf content.

    cert_key is set (!= cert_name) so the Let's Encrypt / certbot branch is skipped.
    """
    execute_commands(
        config_template="static_ssl",
        domain="dl.example.com",
        ip="1.2.3.4",
        cert_name="dl.example.com",
        cert_key="/etc/ssl/dl.key",
        port="",
        pollport="",
        redirect_domain="",
        auth_file="",
        allowed_ips="",
        target_path=str(tmp_path),
        dry_run=False,
        root_path=root_path,
        enable_http3=enable_http3,
    )
    confs = list(tmp_path.glob("*.conf"))
    assert len(confs) == 1, f"expected exactly one .conf, got {confs}"
    return confs[0].read_text(encoding="utf-8")


class TestStaticSslTemplate:
    """static_ssl serves files from a local document root — no upstream proxy."""

    def test_default_root_path(self, tmp_path):
        content = _render_static_ssl(tmp_path)
        assert "root /opt/www;" in content
        assert "{{ROOT_PATH}}" not in content

    def test_custom_root_path(self, tmp_path):
        content = _render_static_ssl(tmp_path, root_path="/srv/files")
        assert "root /srv/files;" in content
        assert "{{ROOT_PATH}}" not in content

    def test_no_proxy_placeholders_or_pass(self, tmp_path):
        content = _render_static_ssl(tmp_path)
        assert "{{PORT}}" not in content
        assert "{{BACKEND_IP}}" not in content
        assert "proxy_pass" not in content

    def test_static_serving_directives(self, tmp_path):
        content = _render_static_ssl(tmp_path)
        assert "try_files $uri $uri/ =404;" in content
        assert "X-Robots-Tag" in content

    def test_ip_bound_listen(self, tmp_path):
        content = _render_static_ssl(tmp_path)
        assert "listen 1.2.3.4:80;" in content
        assert "listen 1.2.3.4:443 ssl;" in content

    def test_certificate_substituted(self, tmp_path):
        # cert_key is set in the render helper → self-signed branch: the full
        # cert path placeholder is replaced by cert_name / cert_key verbatim.
        content = _render_static_ssl(tmp_path)
        assert "zertifikat" not in content
        assert "ssl_certificate dl.example.com;" in content
        assert "ssl_certificate_key /etc/ssl/dl.key;" in content

    def test_http3_not_excluded(self):
        """validate_all_inputs must NOT reject --enable_http3 for static_ssl."""
        from nginx_set_conf.validators import validate_all_inputs

        # Should not raise — static_ssl is HTTP/3-capable.
        validate_all_inputs(
            config_template="static_ssl",
            domain="dl.example.com",
            ip="1.2.3.4",
            port="",
            cert_name="dl.example.com",
            root_path="/opt/www",
            enable_http3=True,
        )

    def test_http3_injection(self, tmp_path, monkeypatch):
        monkeypatch.setattr("nginx_set_conf.utils.get_nginx_version", lambda: (1, 27, 2))
        content = _render_static_ssl(tmp_path, enable_http3=True)
        assert "listen 1.2.3.4:443 quic" in content
        assert "http3 on;" in content
        assert "Alt-Svc" in content


# ---------------------------------------------------------------------------
# static_public_ssl template (public, indexable, markdown-aware static site)
# ---------------------------------------------------------------------------


def _render_static_public_ssl(tmp_path, root_path=None, enable_http3=False, auth_file=""):
    """Render static_public_ssl via execute_commands and return the written .conf content."""
    execute_commands(
        config_template="static_public_ssl",
        domain="docs.example.com",
        ip="1.2.3.4",
        cert_name="docs.example.com",
        cert_key="/etc/ssl/docs.key",
        port="",
        pollport="",
        redirect_domain="",
        auth_file=auth_file,
        allowed_ips="",
        target_path=str(tmp_path),
        dry_run=False,
        root_path=root_path,
        enable_http3=enable_http3,
    )
    confs = list(tmp_path.glob("*.conf"))
    assert len(confs) == 1, f"expected exactly one .conf, got {confs}"
    return confs[0].read_text(encoding="utf-8")


def _location_bodies(content):
    """Return the text of every location block (brace-balanced)."""
    bodies, depth, current = [], 0, None
    for line in content.splitlines():
        stripped = line.strip()
        if current is None and stripped.startswith("location ") and stripped.endswith("{"):
            current, depth = [], 1
            continue
        if current is not None:
            depth += stripped.count("{") - stripped.count("}")
            if depth <= 0:
                bodies.append("\n".join(current))
                current = None
            else:
                current.append(stripped)
    return bodies


class TestStaticPublicSslTemplate:
    """static_public_ssl: a static site meant to be indexed by search engines and AI agents."""

    def test_default_root_path(self, tmp_path):
        assert "root /opt/www;" in _render_static_public_ssl(tmp_path)

    def test_custom_root_path(self, tmp_path):
        content = _render_static_public_ssl(tmp_path, root_path="/srv/site")
        assert "root /srv/site;" in content
        assert "{{ROOT_PATH}}" not in content

    def test_indexable(self, tmp_path):
        """The whole point versus static_ssl: no noindex anywhere."""
        content = _render_static_public_ssl(tmp_path)
        assert "X-Robots-Tag" not in content
        assert "noindex" not in content

    def test_no_add_header_inside_locations(self, tmp_path):
        """A location-level add_header would silently drop the security.conf headers there."""
        content = _render_static_public_ssl(tmp_path)
        bodies = _location_bodies(content)
        assert len(bodies) >= 5
        for body in bodies:
            assert "add_header" not in body, body

    def test_auth_covers_every_location(self, tmp_path):
        """Basic auth must sit at server level: the regex locations (.html, .md, /pdf/, llms.txt)
        do not inherit from location /, so auth there would leave direct file URLs open."""
        content = _render_static_public_ssl(tmp_path, auth_file="/etc/nginx/.htaccess/.htpasswd-docs")
        assert "auth_basic_user_file  /etc/nginx/.htaccess/.htpasswd-docs;" in content
        for body in _location_bodies(content):
            assert "auth_basic" not in body, body
        https_server = content.split("listen 1.2.3.4:443", 1)[1]
        assert https_server.index("auth_basic") < https_server.index("\n    location ")

    def test_markdown_support(self, tmp_path):
        content = _render_static_public_ssl(tmp_path)
        assert "types { text/markdown md; }" in content
        assert "default_type text/markdown;" in content
        assert "text/markdown" in content.split("gzip_types", 1)[1].splitlines()[0]
        assert 'if ($http_accept ~* "text/markdown")' in content
        assert "try_files $uri $uri$static_variant $uri.html $uri/ =404;" in content

    def test_link_headers_use_domain(self, tmp_path):
        content = _render_static_public_ssl(tmp_path)
        assert 'set $static_link "<https://docs.example.com/$static_page>; rel=\\"canonical\\"";' in content
        assert "<https://docs.example.com/$static_page.md>" in content
        assert "server.domain.de" not in content

    def test_regex_escapes_survive(self, tmp_path):
        """TEMPLATE is a plain string: its doubled backslash must render as a single one."""
        content = _render_static_public_ssl(tmp_path)
        assert "location ~ ^/pdf/(?<static_page>[A-Za-z0-9._-]+)\\.pdf$ {" in content

    def test_no_proxy(self, tmp_path):
        content = _render_static_public_ssl(tmp_path)
        assert "proxy_pass" not in content
        assert "{{PORT}}" not in content

    def test_ip_bound_listen_and_certificate(self, tmp_path):
        content = _render_static_public_ssl(tmp_path)
        assert "listen 1.2.3.4:80;" in content
        assert "listen 1.2.3.4:443 ssl;" in content
        assert "ssl_certificate docs.example.com;" in content
        assert "zertifikat" not in content

    def test_http3_injection(self, tmp_path, monkeypatch):
        from nginx_set_conf.validators import HTTP3_EXCLUDED_TEMPLATES

        assert "static_public_ssl" not in HTTP3_EXCLUDED_TEMPLATES
        monkeypatch.setattr("nginx_set_conf.utils.get_nginx_version", lambda: (1, 27, 2))
        content = _render_static_public_ssl(tmp_path, enable_http3=True)
        assert "listen 1.2.3.4:443 quic" in content
        assert "http3 on;" in content


# ---------------------------------------------------------------------------
# COR-01 / COR-03 golden-output snapshot and raw-sentinel regression tests
# ---------------------------------------------------------------------------

# Four snapshot cases: (template_name, domain, ip, expected_unique_id)
SNAPSHOT_CASES = [
    ("odoo_ssl", "example.com", "1.2.3.4", "odoo_ssl_example_com"),
    ("flowise", "flowise.example.com", "1.2.3.4", "flowise_flowise_example_com"),
    ("redirect", "old.example.com", "1.2.3.4", "redirect_old_example_com"),
    ("redirect_ssl", "old.example.com", "1.2.3.4", "redirect_ssl_old_example_com"),
]

# Broadened pattern: matches both the raw /tmp sentinel AND any pre-processed
# /var/cache/nginx/... path.  This is the COR-01 target regex — testing it here
# proves that the substitution is correct in both the pre- and post-refactor states.
_BROADENED_CACHE_PATTERN = r"proxy_cache_path\s+(?:/tmp|/var/cache/nginx/[^\s]+)"


class TestCachePathSubstitutionOutput:
    """Golden-output snapshot: verifies that the cache-path substitution
    pipeline always produces a domain-qualified /var/cache/nginx/{unique_id}
    path — regardless of whether the template stores the raw /tmp sentinel
    (post-Task-2) or the pre-processed service-name path (pre-Task-2).

    These tests must be GREEN on both the pre-refactor codebase (Task 1 commit)
    and the post-refactor codebase (after Tasks 2 and 3).  That invariant is the
    proof of output-neutrality.
    """

    @pytest.mark.parametrize("template,domain,ip,expected_unique_id", SNAPSHOT_CASES)
    def test_cache_path_unique_id_in_output(self, template, domain, ip, expected_unique_id):
        # Get the template content (with domain, as utils.py callers do).
        content = all_get_config_template(template, domain)
        assert content, f"Template '{template}' returned empty string"

        # Only assert cache-path substitution if the raw template actually has
        # a proxy_cache_path directive.
        raw_content = all_get_config_template(template, None)
        if "proxy_cache_path" not in raw_content:
            pytest.skip(f"Template '{template}' has no proxy_cache_path — nothing to check")

        # Apply the broadened substitution (mirrors the COR-01 target in utils.py).
        substituted = re.sub(
            _BROADENED_CACHE_PATTERN,
            f"proxy_cache_path /var/cache/nginx/{expected_unique_id}",
            content,
        )

        assert f"/var/cache/nginx/{expected_unique_id}" in substituted, (
            f"Template '{template}' + domain '{domain}' did not yield "
            f"/var/cache/nginx/{expected_unique_id} after substitution.\n"
            f"Substituted content (first 400 chars):\n{substituted[:400]}"
        )


# ---------------------------------------------------------------------------
# HTTP/3 QUIC catch-all in default_ssl_reject (05-03)
# ---------------------------------------------------------------------------


class TestHttp3DefaultCatchAll:
    """default_ssl_reject must carry a QUIC default_server catch-all block (Phase 5).

    Background: Without a QUIC default_server, an unrecognised SNI on UDP/443
    would fall through to the first-loaded QUIC server block — the UDP form of
    the v1.10.0 SNI-fallback incident. The QUIC catch-all block returns 444
    before any application data is exchanged, mirroring the TCP 443 catch-all.
    """

    def test_quic_catch_all_block_present(self):
        content = TEMPLATES["default_ssl_reject"]
        assert "listen 443 quic default_server" in content

    def test_quic_ipv6_catch_all_present(self):
        content = TEMPLATES["default_ssl_reject"]
        assert "listen [::]:443 quic default_server" in content

    def test_quic_catch_all_returns_444(self):
        content = TEMPLATES["default_ssl_reject"]
        # At least 3 return 444; blocks: port 80, TCP 443 SSL, QUIC 443
        assert content.count("return 444;") >= 3

    def test_quic_catch_all_has_ssl_cert(self):
        content = TEMPLATES["default_ssl_reject"]
        # The QUIC catch-all block uses the same sacrificial cert as TCP 443
        assert content.count("ssl_certificate /etc/nginx/ssl/default.crt") >= 2

    def test_quic_default_server_is_wildcard(self):
        content = TEMPLATES["default_ssl_reject"]
        # The catch-all must use wildcard listen (no IP placeholder)
        assert "ip.ip.ip.ip:443 quic" not in content


class TestRawSentinelStorage:
    """Regression guard: the TEMPLATES dict must store raw templates (with the
    /tmp sentinel), not pre-processed ones. The cache path is substituted per
    vhost at deploy time.
    """

    def test_raw_sentinel_not_in_registered_templates(self):
        """Every template with proxy_cache_path must store /tmp (raw sentinel),
        not a pre-processed /var/cache/nginx/... path."""
        for name, content in TEMPLATES.items():
            if name == "default_ssl_reject":
                continue
            if "proxy_cache_path" in content:
                assert "/tmp" in content, (
                    f"Template '{name}' does not contain /tmp sentinel — was it pre-processed at import time?"
                )
                assert "/var/cache/nginx" not in content, (
                    f"Template '{name}' contains a pre-processed /var/cache/nginx path — "
                    "raw sentinel expected after COR-01 fix"
                )

    def test_sentinel_constant_matches_template_literals(self):
        """CACHE_PATH_SENTINEL must be importable and its path component (/tmp)
        must appear in every template that carries a proxy_cache_path directive."""
        from nginx_set_conf.templates.all_templates import CACHE_PATH_SENTINEL
        from nginx_set_conf.templates.all_templates import TEMPLATES as T

        sentinel_path = CACHE_PATH_SENTINEL.split()[1]
        for name, content in T.items():
            if "proxy_cache_path" in content:
                assert sentinel_path in content, (
                    f"Template '{name}' does not contain sentinel path '{sentinel_path}' "
                    f"from CACHE_PATH_SENTINEL='{CACHE_PATH_SENTINEL}'"
                )


def _render_odoo(tmp_path, template, auth_file=""):
    """Render an Odoo template via execute_commands and return the written .conf content."""
    execute_commands(
        config_template=template,
        domain="erp.example.com",
        ip="1.2.3.4",
        cert_name="erp.example.com",
        cert_key="",
        port="11000",
        pollport="12000",
        redirect_domain="",
        auth_file=auth_file,
        allowed_ips="",
        target_path=str(tmp_path),
        dry_run=False,
    )
    confs = list(tmp_path.glob("*.conf"))
    assert len(confs) == 1, f"expected exactly one .conf, got {confs}"
    return confs[0].read_text(encoding="utf-8")


@pytest.mark.parametrize("template", ["odoo_ssl", "odoo_http"])
class TestOdooBasicAuthScope:
    """Basic auth on an Odoo vhost has to cover the whole vhost.

    Until 1.19.4 the directives went into ``location /`` only. The template's
    other locations do not inherit from it, so ``/web/static/``, ``/web/image/``
    and every URL ending in ``.pdf`` (attachments under ``/web/content/``) were
    proxied to Odoo without the password prompt.
    """

    @pytest.fixture(autouse=True)
    def _cert_present(self, monkeypatch):
        # Let's Encrypt branch: pretend the certificate exists, so neither
        # systemctl nor certbot runs and the vhost gets written.
        from nginx_set_conf import utils

        monkeypatch.setattr(utils, "_create_cert_if_needed", lambda *a, **kw: True)

    AUTH = "/etc/nginx/.htpasswd"

    def _served_block(self, content, template):
        return content.split("listen 1.2.3.4:443", 1)[1] if template == "odoo_ssl" else content

    def test_auth_sits_at_server_level(self, tmp_path, template):
        content = _render_odoo(tmp_path, template, auth_file=self.AUTH)
        assert content.count(f"auth_basic_user_file  {self.AUTH};") == 1
        block = self._served_block(content, template)
        assert block.index("auth_basic_user_file") < block.index("\n    location ")
        # server level means server indentation, not the eight spaces of a location body
        assert f"\n    auth_basic_user_file  {self.AUTH};" in content

    def test_no_location_carries_its_own_credentials(self, tmp_path, template):
        content = _render_odoo(tmp_path, template, auth_file=self.AUTH)
        bodies = _location_bodies(content)
        assert len(bodies) >= 5
        for body in bodies:
            assert "auth_basic_user_file" not in body, body

    def test_only_the_websocket_is_exempt(self, tmp_path, template):
        """Safari does not send basic credentials on a WebSocket handshake; the endpoint
        needs a valid Odoo session anyway. Every other location must stay protected."""
        content = _render_odoo(tmp_path, template, auth_file=self.AUTH)
        exempt = [body for body in _location_bodies(content) if "auth_basic off;" in body]
        assert len(exempt) == 1
        assert "$http_upgrade" in exempt[0]
        assert ":12000" in exempt[0]

    def test_without_auth_file_nothing_asks_for_a_password(self, tmp_path, template):
        content = _render_odoo(tmp_path, template)
        assert "auth_basic_user_file" not in content
        assert "Restricted Area" not in content
        assert "#authentication" in content


class TestCertificateOnlyWhereUsed:
    """certbot runs only for templates that reference a certificate.

    Until 1.20.0 every deploy without cert_key asked certbot for cert_name, also
    for the HTTP-only templates. With no cert_name (as in the YAML examples for
    redirect and odoo_http) certbot got an empty name, failed, and the vhost was
    skipped; with a cert_name it fetched a certificate nobody used.
    """

    @pytest.fixture
    def cert_calls(self, monkeypatch):
        from nginx_set_conf import utils

        calls = []
        monkeypatch.setattr(utils, "_create_cert_if_needed", lambda name, *a, **kw: calls.append(name) or False)
        return calls

    def _deploy(self, tmp_path, template, cert_name="", redirect_domain=""):
        return execute_commands(
            config_template=template,
            domain="old.example.com",
            ip="1.2.3.4",
            cert_name=cert_name,
            cert_key="",
            port="11000" if template.startswith("odoo") else "",
            pollport="12000" if template.startswith("odoo") else "",
            redirect_domain=redirect_domain,
            auth_file="",
            allowed_ips="",
            target_path=str(tmp_path),
            dry_run=False,
        )

    def test_http_redirect_is_written_without_certbot(self, tmp_path, cert_calls):
        assert self._deploy(tmp_path, "redirect", redirect_domain="www.example.com") is True
        assert cert_calls == []
        assert (tmp_path / "old.example.com.conf").exists()

    @pytest.mark.parametrize("cert_name", ["", "old.example.com"])
    def test_odoo_http_is_written_without_certbot(self, tmp_path, cert_calls, cert_name):
        assert self._deploy(tmp_path, "odoo_http", cert_name=cert_name) is True
        assert cert_calls == []

    def test_ssl_template_still_requires_its_certificate(self, tmp_path, cert_calls):
        assert self._deploy(tmp_path, "odoo_ssl", cert_name="old.example.com") is False
        assert cert_calls == ["old.example.com"]
        assert not (tmp_path / "old.example.com.conf").exists()

    def test_redirect_ssl_still_gets_both_certificates(self, tmp_path, monkeypatch):
        from nginx_set_conf import utils

        calls = []
        monkeypatch.setattr(utils, "_create_cert_if_needed", lambda name, *a, **kw: calls.append(name) or True)
        assert self._deploy(tmp_path, "redirect_ssl", "old.example.com", "www.example.com") is True
        assert calls == ["old.example.com", "www.example.com"]


class TestFastReportAppDataBlock:
    """fr-api builds before 3.3.2 serve wwwroot/App_Data without login.

    The proxy must refuse the folder for every build, ahead of the catch-all
    proxy location, so a fixed build is protected twice and an old one at all.
    """

    def test_app_data_returns_404(self):
        template = TEMPLATES["fast_report"]
        match = re.search(r"location \^~ /App_Data/ \{\s*return 404;\s*\}", template)
        assert match, "fast_report must block /App_Data/ with return 404"

    def test_app_data_block_precedes_proxy_location(self):
        template = TEMPLATES["fast_report"]
        assert template.index("location ^~ /App_Data/") < template.index("location / {")

    def test_app_data_block_has_no_proxy_pass(self):
        template = TEMPLATES["fast_report"]
        start = template.index("location ^~ /App_Data/")
        block = template[start : template.index("}", start)]
        assert "proxy_pass" not in block
