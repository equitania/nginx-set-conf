"""
Central file for all NGINX configuration templates.

This module imports all individual template modules and provides
a single dictionary for accessing them.
"""

from nginx_set_conf.templates.code_server import TEMPLATE as CODE_SERVER_TEMPLATE
from nginx_set_conf.templates.default_ssl_reject import TEMPLATE as DEFAULT_SSL_REJECT_TEMPLATE
from nginx_set_conf.templates.fast_report import TEMPLATE as FAST_REPORT_TEMPLATE
from nginx_set_conf.templates.flowise import TEMPLATE as FLOWISE_TEMPLATE
from nginx_set_conf.templates.guacamole import TEMPLATE as GUACAMOLE_TEMPLATE
from nginx_set_conf.templates.kasm import TEMPLATE as KASM_TEMPLATE
from nginx_set_conf.templates.mailpit import TEMPLATE as MAILPIT_TEMPLATE
from nginx_set_conf.templates.n8n import TEMPLATE as N8N_TEMPLATE
from nginx_set_conf.templates.nextcloud import TEMPLATE as NEXTCLOUD_TEMPLATE
from nginx_set_conf.templates.odoo_http import TEMPLATE as ODOO_HTTP_TEMPLATE
from nginx_set_conf.templates.odoo_ssl import TEMPLATE as ODOO_SSL_TEMPLATE
from nginx_set_conf.templates.patchmon import TEMPLATE as PATCHMON_TEMPLATE
from nginx_set_conf.templates.pgadmin import TEMPLATE as PGADMIN_TEMPLATE
from nginx_set_conf.templates.portainer import TEMPLATE as PORTAINER_TEMPLATE
from nginx_set_conf.templates.pwa import TEMPLATE as PWA_TEMPLATE
from nginx_set_conf.templates.qdrant import TEMPLATE as QDRANT_TEMPLATE
from nginx_set_conf.templates.redirect import TEMPLATE as REDIRECT_TEMPLATE
from nginx_set_conf.templates.redirect_ssl import TEMPLATE as REDIRECT_SSL_TEMPLATE
from nginx_set_conf.templates.roundcube import TEMPLATE as ROUNDCUBE_TEMPLATE
from nginx_set_conf.templates.stalwart import TEMPLATE as STALWART_TEMPLATE
from nginx_set_conf.templates.static_public_ssl import TEMPLATE as STATIC_PUBLIC_SSL_TEMPLATE
from nginx_set_conf.templates.static_ssl import TEMPLATE as STATIC_SSL_TEMPLATE
from nginx_set_conf.templates.supabase import TEMPLATE as SUPABASE_TEMPLATE
from nginx_set_conf.templates.wordpress import TEMPLATE as WORDPRESS_TEMPLATE

# Sentinel string used as the raw cache-path placeholder in every template that
# declares a proxy_cache_path directive.  Defined once here so that the utils.py
# substitution regex and template files share a single authoritative value —
# any future change to the literal propagates automatically to both sites.
CACHE_PATH_SENTINEL = "proxy_cache_path /tmp"


# Replace cache paths to avoid conflicts
def replace_cache_path(template, service_name, domain=None):
    """Replace the cache path in a template with a unique path based on service name and domain.
    Also replace the zone name to be unique for each service.
    Also replace the limit_req_zone name to be unique per service.

    Args:
        template (str): The nginx config template
        service_name (str): Name of the service to create unique path
        domain (str, optional): Domain name to ensure unique cache paths when
                               multiple instances of the same service are running

    Returns:
        str: Template with updated cache path and zone name
    """
    import re

    # If domain is provided, create a unique identifier using domain
    if domain:
        # Convert domain to a valid directory name by replacing dots with underscores
        domain_id = domain.replace(".", "_")
        unique_id = f"{service_name}_{domain_id}"
    else:
        unique_id = service_name

    # Create unique names based on the service and optional domain
    cache_zone_name = f"{unique_id}_cache"
    limit_zone_name = f"{unique_id}_limit"

    # First replace the cache path
    updated_template = template.replace(CACHE_PATH_SENTINEL, f"proxy_cache_path /var/cache/nginx/{unique_id}")

    # Then replace the cache zone name
    updated_template = updated_template.replace("keys_zone=my_cache:", f"keys_zone={cache_zone_name}:")

    # Use regex to properly replace the limit_req_zone with size intact
    # Example: limit_req_zone $binary_remote_addr$http_x_forwarded_for zone=iprl:16m rate=500r/m;
    # Changed to: limit_req_zone $binary_remote_addr$http_x_forwarded_for zone=service_name_limit:16m rate=500r/m;
    limit_req_pattern = r"limit_req_zone\s+\$binary_remote_addr\$http_x_forwarded_for\s+zone=iprl:(\d+[kKmMgG])\s+rate=(\d+[rR]/[mshd]);"

    def replace_limit_req(match):
        size = match.group(1)  # Captures the size (e.g., '16m')
        rate = match.group(2)  # Captures the rate (e.g., '500r/m')
        return f"limit_req_zone $binary_remote_addr$http_x_forwarded_for zone={limit_zone_name}:{size} rate={rate};"

    updated_template = re.sub(limit_req_pattern, replace_limit_req, updated_template)

    # Also replace any references to the zone in limit_req directives
    # Example: limit_req zone=iprl burst=500 nodelay;
    # Changed to: limit_req zone=service_name_limit burst=500 nodelay;
    updated_template = re.sub(
        r"limit_req\s+zone=iprl(\s+[^;]*);", f"limit_req zone={limit_zone_name}\\1;", updated_template
    )

    return updated_template


# Weitere Templates hier hinzufügen, wenn sie erstellt wurden

# Dictionary mit allen Templates für einfachen Zugriff.
# Templates are stored RAW — the proxy_cache_path /tmp sentinel is NOT
# substituted here.  All cache-path rewriting is performed by a single
# authoritative pass in utils.py execute_commands (COR-01).
TEMPLATES = {
    "code_server": CODE_SERVER_TEMPLATE,
    # default_ssl_reject has no proxy_cache_path / limit_req_zone, so it is
    # registered verbatim without replace_cache_path().
    "default_ssl_reject": DEFAULT_SSL_REJECT_TEMPLATE,
    "fast_report": FAST_REPORT_TEMPLATE,
    "nextcloud": NEXTCLOUD_TEMPLATE,
    "portainer": PORTAINER_TEMPLATE,
    "odoo_http": ODOO_HTTP_TEMPLATE,
    "odoo_ssl": ODOO_SSL_TEMPLATE,
    "pgadmin": PGADMIN_TEMPLATE,
    "pwa": PWA_TEMPLATE,
    "mailpit": MAILPIT_TEMPLATE,
    "redirect": REDIRECT_TEMPLATE,
    "redirect_ssl": REDIRECT_SSL_TEMPLATE,
    # static_ssl serves files from a local document root — no proxy_cache_path /
    # limit_req_zone, registered verbatim like default_ssl_reject.
    "static_ssl": STATIC_SSL_TEMPLATE,
    # static_public_ssl: same verbatim registration; indexable and markdown-aware.
    "static_public_ssl": STATIC_PUBLIC_SSL_TEMPLATE,
    "n8n": N8N_TEMPLATE,
    "kasm": KASM_TEMPLATE,
    "qdrant": QDRANT_TEMPLATE,
    "supabase": SUPABASE_TEMPLATE,
    "flowise": FLOWISE_TEMPLATE,
    "guacamole": GUACAMOLE_TEMPLATE,
    "patchmon": PATCHMON_TEMPLATE,
    "wordpress": WORDPRESS_TEMPLATE,
    "stalwart": STALWART_TEMPLATE,
    "roundcube": ROUNDCUBE_TEMPLATE,
    # Weitere Templates hier hinzufügen, wenn sie erstellt wurden
}

# One-line description per template, shown by `nginx-set-conf templates` and the
# interactive prompt. Every key of TEMPLATES needs an entry (enforced by a test),
# so the list in the help can no longer drift from the registry.
TEMPLATE_DESCRIPTIONS = {
    "code_server": "code-server with ssl",
    "default_ssl_reject": "Catch-all for unknown SNI (installed by 'setup-default')",
    "fast_report": "FastReport with ssl",
    "flowise": "Flowise AI with ssl/http2",
    "guacamole": "Apache Guacamole with ssl/http2 and WebSocket",
    "kasm": "Kasm Workspaces with ssl/http2",
    "mailpit": "Mailpit with ssl/http2",
    "n8n": "n8n with ssl/http2",
    "nextcloud": "NextCloud with ssl",
    "odoo_http": "Odoo only http",
    "odoo_ssl": "Odoo with ssl",
    "patchmon": "PatchMon with ssl/http2 and WebSocket",
    "pgadmin": "pgAdmin4 with ssl",
    "portainer": "Portainer with ssl",
    "pwa": "Progressive Web App with ssl",
    "qdrant": "Qdrant vector database with ssl/http2 and gRPC",
    "redirect": "Redirect domain without ssl",
    "roundcube": "Roundcube webmail with ssl/http2",
    "redirect_ssl": "Redirect domain with ssl",
    "static_public_ssl": "Static site with ssl, indexable and markdown-aware",
    "static_ssl": "Static files with ssl, not indexed (noindex)",
    "stalwart": "Stalwart mail server (WebUI, JMAP, CalDAV/CardDAV) with ssl/http2",
    "supabase": "Supabase database server with ssl/http2",
    "wordpress": "WordPress (Docker, Apache image) with ssl/http2, login rate limit and MCP endpoint",
}


def get_config_template(config_template_name, domain=None):
    """
    Get the raw template string by name.

    Returns the template exactly as stored in TEMPLATES — with the raw
    proxy_cache_path /tmp sentinel intact.  Cache-path substitution
    (sentinel → /var/cache/nginx/{unique_id}) is performed by
    utils.py execute_commands as the single authoritative rewrite site
    (COR-01).  The domain parameter is accepted for API compatibility
    but is not used here.

    Args:
        config_template_name (str): Name of the template to retrieve
        domain (str, optional): Accepted for API compatibility; unused.

    Returns:
        str: Raw template content or empty string if not found
    """
    if config_template_name in TEMPLATES:
        return TEMPLATES[config_template_name]
    return ""
