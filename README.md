# nginx-set-conf

[🇬🇧 English Version](#english-version) | [🇩🇪 Deutsche Version](#deutsche-version)

---

## 🇬🇧 English Version

A simple Python library that helps you create nginx configurations for different Docker-based applications with nginx as reverse proxy, including configuration verification features.

### Features

- **Template-based configuration**: Support for 15+ pre-built templates
- **SSL/TLS support**: Automatic Let's Encrypt integration
- **IPv6 support**: `--ip` and `--backend_ip` parameters accept both IPv4 and IPv6 addresses with automatic bracket formatting
- **Backend IP configuration**: Optional `--backend_ip` parameter for non-localhost backends (default: 127.0.0.1)
- **IP access restrictions**: Optional IP whitelist/blacklist functionality
- **Input validation**: Comprehensive validation for IP, domain, port, certificate, and template parameters
- **Security hardening**: Shell injection prevention, specific exception handling, structured logging
- **Configuration verification**: Check consistency between local and server files
- **Configuration verification**: Check if required nginx files exist
- **Backup functionality**: Automatic backup of server configurations
- **Dry run mode**: Test configurations without applying changes
- **PDF MIME-Type optimization**: Enhanced PDF handling for Odoo applications
- **IP-bound listen directives** (v1.11.0+): templates bind `listen` to the `--ip` value, which avoids both DNS-parse-time failures (hostname-bound listens) and SNI fallback leaks (wildcard listens)
- **Intranet support**: Optional wildcard listen via `--disable_domain_listen` for internal networks without a stable public IP

### Installation

#### Requirements

- Python (>= 3.10)
- click (>= 8.2.1)
- PyYAML (>= 6.0.2)

Use the package manager [pip](https://pip.pypa.io/en/stable/) to install nginx-set-conf:

```bash
pip install nginx-set-conf

# Or using uv
uv pip install nginx-set-conf
```

### Usage

#### Basic Usage

Since v1.19.0 the tool is organised in subcommands. `nginx-set-conf --help` shows only the commands; `nginx-set-conf COMMAND --help` shows the options of one command.

```bash
nginx-set-conf --help                 # overview of the commands
nginx-set-conf deploy --help          # all deploy options, grouped
nginx-set-conf --config_path=/root/docker-builds/ngx-conf   # standard server run
```

| Command | Purpose |
|---|---|
| `deploy` | Generate vhost configs (YAML folder or options), `nginx -t`, reload |
| `wizard` | Create YAML vhost files step by step, then optionally deploy them |
| `show TEMPLATE` | Print a template without applying it |
| `templates` | List the available templates |
| `verify` | Compare the base configs on the server with the embedded ones |
| `sync [--force]` | Write the embedded base configs to the server (with backup) |
| `backup` | Back up the current nginx configuration |
| `setup-default` | Install the catch-all for unknown SNI (`00-default.conf`) |
| `migrate` | Rewrite hostname-bound listen directives to wildcard |

The flag-only form of earlier versions keeps working unchanged: `--config_path=…`, `--verify_config`, `--sync_config --force`, `--backup_config`, `--setup_default`, `--migrate_to_wildcard` and `--show_template` are routed to the matching command. The one change: `nginx-set-conf` without any argument now prints the overview; the interactive prompt is started with `nginx-set-conf deploy`.

#### YAML wizard (v1.20.0)

`nginx-set-conf wizard` creates the YAML files for you. Pick a template from an arrow-key list (type to filter), then answer only the questions that template needs — ports for Odoo, the gRPC port for Qdrant, the target domain for a redirect, the document root for static sites. The server IP is pre-filled, the certificate name defaults to the domain, and the usual ports are suggested. Every answer is checked with the deploy's own validation as you type. Rarely used settings (backend IP, basic auth, IP allow-list, HTTP/3, wildcard listen) only come up if you ask for them.

Before saving you see a summary. *Save to `<domain>.yaml`* writes the vhost to its own file in `/root/docker-builds/ngx-conf` (change it with `--config_path`). *Save to a file with a name of your choice…* asks for a plain file name such as `demo-kpi` (`.yaml` is added). To keep several instances together — say three Odoo containers — save the first one that way and pick *Add to …* for the next: the menu offers the files saved in this run and, via *Add to another file in the folder…*, every other vhost file there. A file that already holds vhosts is never overwritten: a new domain is appended, an entry for the same domain is replaced. *Change answers* asks the same vhost again with your answers pre-filled; nothing is saved until you pick a file. The wizard warns if the domain already exists in the folder. Then choose *Add another vhost*, *Finish* or *Cancel*. *Finish* lists the new files and asks whether to deploy them right away — only those files, with the usual pre-flight, `nginx -t` and reload. Ctrl-C discards only the vhost being entered; files already saved stay.

```bash
nginx-set-conf wizard                    # files go to /root/docker-builds/ngx-conf
nginx-set-conf wizard --dry_run          # the optional deploy at the end changes nothing
```

#### Supported Templates

- `code_server` - Code-server with SSL
- `default_ssl_reject` - Default `server_name _` catch-all that closes unknown SNI (installed via `--setup_default`)
- `fast_report` - FastReport with SSL
- `flowise` - Flowise AI with SSL/HTTP2
- `guacamole` - Apache Guacamole with SSL/HTTP2 and WebSocket
- `kasm` - Kasm Workspaces with SSL/HTTP2
- `mailpit` - Mailpit with SSL/HTTP2
- `n8n` - n8n with SSL/HTTP2
- `nextcloud` - NextCloud with SSL
- `odoo_http` - Odoo HTTP only
- `odoo_ssl` - Odoo with SSL
- `patchmon` - Patch monitoring with SSL/HTTP2
- `pgadmin` - pgAdmin4 with SSL
- `portainer` - Portainer with SSL
- `pwa` - Progressive Web App with SSL
- `qdrant` - Qdrant vector database with SSL/HTTP2 and gRPC
- `redirect` - Domain redirect without SSL
- `redirect_ssl` - Domain redirect with SSL
- `roundcube` - Roundcube webmail (Docker, Apache image) with SSL/HTTP2: upload limit 32M for attachments, 300 s proxy timeouts, robots.txt disallow, optional basic auth. Pairs with `stalwart`: Roundcube talks IMAP/SMTP to the mail host directly, nginx only serves the web UI. Keep `ROUNDCUBEMAIL_UPLOAD_MAX_FILESIZE` below the proxy limit
- `stalwart` - Stalwart mail server (WebUI, JMAP, CalDAV/CardDAV) with SSL/HTTP2: unbuffered, single-entry `X-Forwarded-For`, long timeouts, no upload limit at the proxy, no basic auth. Needs `STALWART_PUBLIC_URL=https://<domain>` and client IP source `xForwardedFor` with one hop on the Stalwart side; `autoconfig.`, `autodiscover.` and `mta-sts.` names are further entries with the same template and port
- `static_public_ssl` - Public static site meant to be found by search engines and AI agents: clean URLs (`/page` serves `page.html`), markdown served as `text/markdown` (gzip, CORS, and the `.md` variant of a page for `Accept: text/markdown`), canonical `Link` headers, and for `/pdf/<name>.pdf` a `Link` to `/<name>.md`. Document root via `--root_path`
- `static_ssl` - Static website / file-download hosting with SSL/HTTP2 (serves files from a local document root, no upstream backend; configure the root with `--root_path`, default `/opt/www`). Sends `X-Robots-Tag: noindex` — use `static_public_ssl` for sites that should be indexed
- `supabase` - Supabase database server with SSL/HTTP2
- `wordpress` - WordPress in Docker (official image, Apache variant) with SSL/HTTP2: login rate limit, blocked `xmlrpc.php` and PHP in uploads, MCP endpoint `/wp-json/mcp/` unbuffered with long timeouts, browser caching for static files. Point the bare domain at it with a `redirect_ssl` entry

#### Configuration Management Options

- `--verify_config` - Check consistency between local and server config files
- `--backup_config` - Create backup of current server configuration
- `--migrate_to_wildcard` - Atomically rewrite hostname-bound listen directives (see below)
- `--setup_default` - Install default_server catch-all for unknown SNI (see below)

### IP-bound Listen Directives (v1.11.0)

**Default behaviour** (since v1.11.0): templates generate
`listen <ip>:80;` / `listen <ip>:443 ssl;` where `<ip>` is the value
passed via `--ip`. IPv6 addresses are automatically wrapped in brackets
(`listen [2001:db8::1]:443 ssl;`). `server_name` still uses the domain
for SNI routing — only the listen socket binding changed.

**Why this is the default**:
1. **No DNS resolution at config-parse time** — nginx does not abort on
   transient DNS failures of the `--domain` host. This was the root cause
   of v1.9.x/v1.10.2 nightly outages.
2. **No SNI fallback to the wrong certificate** — because the socket is
   bound to a specific interface, nginx cannot silently pick the
   first-loaded server block as a fallback for unmatched SNI. This was
   the root cause of the SSL-Cert-Mismatch incident on 21.04.2026.

#### Optional: wildcard listen via `--disable_domain_listen`

For intranet systems without a stable public IP, or when you explicitly
want a wildcard listen socket (`0.0.0.0:443`), set the flag on the
affected invocation:

```bash
nginx-set-conf --config_template odoo_ssl --domain ... --disable_domain_listen
```

**Warning**: wildcard listens without an explicit `default_server` leak
certificates via SNI fallback. Always deploy `default_ssl_reject` first
via `--setup_default` when using wildcards.

#### Optional: bulk migration from old hostname-bound installs

Installations still running the v1.9.x / v1.10.2 hostname-bound default
(`listen <domain>:443 ssl;`) can be migrated to wildcard form atomically
(regenerating with v1.11.0 templates is the preferred path — this
migration tool is for bulk server-side rewrites):

```bash
# 1. Backup the whole /etc/nginx first (optional but recommended)
sudo nginx-set-conf --backup_config

# 2. Atomic rewrite of every hostname-bound listen directive in /etc/nginx/conf.d
#    Creates a timestamped backup, runs `nginx -t`, rolls back on failure.
sudo nginx-set-conf --migrate_to_wildcard

# 3. Install the default_server catch-all (needs wildcard listens to be effective)
sudo nginx-set-conf --setup_default

# 4. Reload
sudo systemctl reload nginx
```

**Never mix styles.** A half-migrated host — some configs on
`listen <domain>:443 ssl;`, others on `listen 443 ssl;` — causes
nginx's SNI routing to serve the wrong TLS certificate for unmatched
names. This is exactly the production incident that motivated v1.10.2.
Either migrate atomically, or stay on the v1.11.0 IP-bound default.

## Manual Migration: Hostname-bound to IP-bound Listen

**Context**: Starting from v1.11.0, all templates use IP-bound listen directives
(`listen <ip>:443 ssl;`) instead of the old hostname-bound form
(`listen <domain>:443 ssl;`). If you have servers still running configs generated
with v1.9.x or v1.10.2, this section describes the safe migration path.

**Why no `--migrate_to_ip_bound` flag?** An atomic bulk rewrite of listen
directives across all server configs carries the same partial-migration risk
that caused the SNI-fallback incident on 21.04.2026 (see v1.10.2 release notes).
The implementation is deferred to v2. The conceptual analog for the wildcard
migration (`--migrate_to_wildcard`) exists, but IP-bound migration requires
knowing each vhost's `--ip` value at rewrite time — that information is not
stored in the generated config file and cannot be reliably extracted.

**Procedure: manual per-vhost regeneration** (the safe path):

```bash
# 1. Identify which configs still use hostname-bound listen directives
grep -l "listen [a-z].*:" /etc/nginx/conf.d/*.conf

# 2. For each affected file, regenerate it with the same parameters you
#    originally used, now adding or confirming the --ip argument.
#    Example — regenerate an Odoo vhost:
sudo nginx-set-conf \
  --config_template odoo_ssl \
  --ip 1.2.3.4 \
  --domain www.example.com \
  --port 8069 \
  --cert_name www.example.com \
  --pollport 8072

# 3. After all vhosts have been regenerated, validate the configuration
sudo nginx -t

# 4. If validation passes, reload nginx
sudo systemctl reload nginx
```

**Key points**:

- Regenerate configs one at a time, not all at once. After each regeneration
  run `nginx -t` to catch any issue early.
- The `--ip` parameter must match the actual IP address of the server
  interface you want nginx to bind to. Do not use the domain name as the IP.
- `server_name` in the generated config still uses the domain — only the
  listen socket binding changes. Name-based virtual hosting and SNI routing
  continue to work as before.
- If you have multiple vhosts on the same server, they all use the same `--ip`
  value (the server's public IP). Regenerate them all before reloading.
- This is a safe operation: regenerating a config replaces only the specific
  `*.conf` file. The running nginx keeps the old config until you reload.

**Tip**: Check your deployment scripts or Ansible playbooks for the original
parameter values (`--domain`, `--port`, `--cert_name`, etc.) so you can
reproduce the exact invocation for each vhost.

### Examples

#### Basic Configuration

```bash
# Using configuration file
nginx-set-conf --config_path server_config

# Direct configuration
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --pollport 8072

# Custom target path
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --target_path /tmp/nginx-test

# Dry run mode
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --dry_run

# With IP access restrictions
nginx-set-conf --config_template flowise --ip 192.168.1.10 --domain secure-flowise.example.com --port 3000 --cert_name secure-flowise.example.com --allowed_ips "192.168.1.0/24,10.0.0.50,203.0.113.100"

# For intranet systems without domain prefix in listen directives
nginx-set-conf --config_template odoo_ssl --ip 192.168.1.100 --domain dev01-a.intra.company.local --port 8069 --cert_name dev01-a.intra.company.local --disable_domain_listen
```

**An invalid entry in the YAML folder is skipped, not fatal (since 1.19.6).** If an entry lacks
`domain`, `ip` or `config_template`, or carries a malformed value (a port like `80 `, a trailing
line break), it is skipped with an `ERROR:` line. The other entries are deployed and nginx is
reloaded as usual. The run then ends with `Error: N vhost(s) skipped: …` and exit code 1 (since
1.19.7; 1.19.6 still exited 0). Before 1.19.6 such an entry aborted the run after the earlier
vhosts were already written.

**On/off keys accept words, not just YAML booleans (since 1.19.7).** `enable_http3` and
`disable_domain_listen` take `true`/`false`, `yes`/`no`, `on`/`off` or `1`/`0`, quoted or not. Before
1.19.7 a quoted `"false"` counted as on. Any other value skips the entry.

#### Template Preview

```bash
# Show template configuration
nginx-set-conf --config_template odoo_ssl --show_template

# Show Qdrant template
nginx-set-conf --config_template qdrant --show_template
```

#### Advanced Examples

```bash
# Qdrant with gRPC support
nginx-set-conf --config_template qdrant --ip 1.2.3.4 --domain vector.example.com --port 6333 --grpcport 6334 --cert_name vector.example.com

# Flowise AI server
nginx-set-conf --config_template flowise --ip 1.2.3.4 --domain flowise.example.com --port 3000 --cert_name flowise.example.com

# Supabase database server
nginx-set-conf --config_template supabase --ip 1.2.3.4 --domain supabase.example.com --port 8000 --cert_name supabase.example.com

# Static website / file-download hosting (no --port; serves files from --root_path)
nginx-set-conf --config_template static_ssl --ip 1.2.3.4 --domain dl.example.com --cert_name dl.example.com --root_path /opt/www

# Public static site for search engines and AI agents (indexable, markdown-aware)
nginx-set-conf --config_template static_public_ssl --ip 1.2.3.4 --domain docs.example.com --cert_name docs.example.com --root_path /var/www/docs.example.com
```

#### IPv6 Support

The `--ip` and `--backend_ip` parameters accept both IPv4 and IPv6 addresses. IPv6 addresses are automatically formatted with brackets in the generated nginx configuration:

```bash
# IPv6 loopback as backend
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --backend_ip ::1

# Full IPv6 backend address
nginx-set-conf --config_template flowise --ip 1.2.3.4 --domain flowise.example.com --port 3000 --cert_name flowise.example.com --backend_ip 2001:db8::1
```

Generated nginx configuration with IPv6:

```nginx
proxy_pass http://[::1]:8069;
```

#### Backend IP Configuration

The `backend_ip` parameter controls the IP address used in `proxy_pass` directives. By default, it is `127.0.0.1` (localhost), which is correct for Docker containers binding to loopback.

```bash
# Default: proxy_pass uses 127.0.0.1 (no --backend_ip needed)
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com

# IPv6 loopback backend
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --backend_ip ::1

# Remote backend
nginx-set-conf --config_template flowise --ip 1.2.3.4 --domain flowise.example.com --port 3000 --cert_name flowise.example.com --backend_ip 192.168.1.50
```

YAML configuration:

```yaml
# Default: no backend_ip needed (uses 127.0.0.1)
My Odoo Server:
  config_template: odoo_ssl
  ip: 1.2.3.4
  domain: app.example.com
  port: 11000
  cert_name: app.example.com

# IPv6 loopback backend
My IPv6 Service:
  config_template: flowise
  ip: 1.2.3.4
  domain: app.example.com
  port: 3000
  cert_name: app.example.com
  backend_ip: "::1"
```

> **Note:** The `ip` parameter is the public server IP (used in commented upstream blocks). The `backend_ip` parameter is the address where the application actually listens (used in `proxy_pass`).

### Configuration Verification

#### 1. Configuration File Check (`--verify_config`)

Compare the three base configuration files on the server with the versions embedded in the tool (SHA256). Changes nothing:

```bash
nginx-set-conf --verify_config
```

**Checked Files:**
- `/etc/nginx/nginx.conf`
- `/etc/nginx/nginxconfig.io/general.conf`
- `/etc/nginx/nginxconfig.io/security.conf`

**Output:**
- ✓ CONSISTENT: server file matches the embedded version
- ✗ INCONSISTENT: file differs or is missing, with the reason
- Server path and size, embedded size, and a summary (`n/3 files consistent`)

#### 2. Configuration Backup (`--backup_config`)

Create automatic backups of current server configuration:

```bash
nginx-set-conf --backup_config
```

**Backup Features:**
- Timestamp-based backup folders: `/var/backups/nginx_set_conf/nginx_config_backup_YYYYMMDD_HHMMSS` (mode 0700, symlinks refused)
- Complete backup of `/etc/nginx/nginx.conf`
- Recursive backup of `nginxconfig.io/` directory
- Logging of all backup operations

#### 3. Automatic Pre-flight Check (v1.16.0)

Every real deployment (single domain, YAML batch, or interactive) now runs an
automatic **pre-flight check** before the new vhost is written. It verifies the
three managed base configs (`nginx.conf`, `general.conf`, `security.conf`)
against the embedded templates and auto-repairs any drift:

1. Detects drift via SHA256 comparison
2. Backs up the current state
3. Re-syncs only the divergent file(s) from the embedded templates
4. Validates with `nginx -t` — on failure it rolls back from the backup and
   aborts the deploy (atomic: no net change)

This guarantees a new domain is never deployed on top of a broken base. The
check is **always on** (no opt-out) and is skipped only for `--dry_run`.

> **Why this matters for Odoo 19:** A `security.conf` carrying a
> Content-Security-Policy that restricts scripts **without `'unsafe-eval'`**
> blocks Odoo 19's OWL template compilation, rendering the login/website page
> blank. The embedded template ships that CSP line commented out, so the
> pre-flight self-heals a drifted server on the next domain deploy. If you ever
> re-enable an nginx-level CSP, it MUST include `'unsafe-eval'` for Odoo.

### Intranet Configuration (disable_domain_listen)

For intranet systems that need a wildcard listen socket instead of the
v1.11.0 default IP-bound form:

#### When to Use

Switch to wildcard listens when:
- The host does not have a stable public IP but must serve a specific
  `server_name` (unusual — prefer IP-bound with the actual intranet IP)
- You are explicitly deploying `default_ssl_reject` via `--setup_default`
  and want every vhost on `0.0.0.0`

Variants:
- **Default (v1.11.0)**: `listen 192.168.1.100:443 ssl;` (IP-bound)
- **Wildcard (opt-in)**: `listen 443 ssl;`

#### Configuration Example

```yaml
intranet-odoo:
  config_template: odoo_ssl
  ip: 192.168.1.100
  domain: dev01-a.intra.company.local
  port: 8069
  cert_name: dev01-a.intra.company.local
  pollport: 8072
  disable_domain_listen: true  # Strip the IP prefix (wildcard listen)
```

#### Command Line Usage

```bash
nginx-set-conf --config_template odoo_ssl \
  --ip 192.168.1.100 \
  --domain dev01-a.intra.company.local \
  --port 8069 \
  --cert_name dev01-a.intra.company.local \
  --disable_domain_listen
```

#### Effect on Configuration

**Without `disable_domain_listen` (v1.11.0 default, IP-bound):**
```nginx
server {
    listen 192.168.1.100:80;
    server_name dev01-a.intra.company.local;
}

server {
    listen 192.168.1.100:443 ssl;
    server_name dev01-a.intra.company.local;
}
```

**With `disable_domain_listen` (wildcard):**
```nginx
server {
    listen 80;
    server_name dev01-a.intra.company.local;
}

server {
    listen 443 ssl;
    server_name dev01-a.intra.company.local;
}
```

**Warning**: wildcard listens without `default_ssl_reject` leak
certificates via SNI fallback. Deploy `--setup_default` first.

## HTTP/3 / QUIC (--enable_http3)

HTTP/3 opt-in support is available since v1.14.0. The `--enable_http3` flag adds QUIC + HTTP/3
listen directives to 17 browser-facing SSL templates. By default the flag is **off** — existing
operators see no change until they explicitly set it. When HTTP/3 is unavailable (wrong nginx
version, firewall closed), browsers automatically fall back to HTTP/2 over TCP and the feature
degrades silently.

### Prerequisites

Before enabling HTTP/3 on any vhost, verify all five of the following:

1. **nginx >= 1.25.0** — QUIC/HTTP/3 was stabilised in nginx 1.25.0 (May 2023). Upgrade paths:
   Debian bookworm-backports, Ubuntu 24.04+, RHEL 9.4+. The tool enforces this requirement:
   it runs `nginx -v` before writing any HTTP/3-emitting config and aborts with a clear
   remediation message if the installed nginx is older than 1.25.0.

2. **Open UDP port 443 in the host firewall**

   > **WARNING — Firewall action required:** HTTP/3 uses UDP/443 in addition to TCP/443. You
   > must open UDP port 443 in your host firewall (`ufw allow 443/udp` or equivalent) separately
   > from TCP/443. Without this, QUIC connections are silently dropped and browsers fall back to
   > HTTP/2 — the Alt-Svc header is effectively dead.

   Since v1.15.0 the tool performs a best-effort advisory check when `--enable_http3` is set:
   if `ufw` is active but carries no inbound rule for UDP/443, it prints a yellow warning (it
   does **not** abort — the firewall may be managed externally, e.g. a cloud security group, so
   the check cannot be authoritative). Only `ufw` is inspected; on other firewalls the check is
   skipped with a short note and you must verify UDP/443 yourself.

- **TLS 1.3 for QUIC** — QUIC negotiates TLS 1.3 at the protocol level, so **no** server-scope `ssl_protocols` directive is injected. The shared TCP/443 (HTTP/2) listener keeps its http-scope `ssl_protocols TLSv1.2 TLSv1.3;`, preserving TLSv1.2 fallback (ROADMAP SC-1)
   block. Clients that cannot negotiate TLS 1.3 fall back to the TCP/HTTP/2 block which keeps
   TLS 1.2 + 1.3 support. No clients are denied — the fallback is seamless.

4. **ECDSA certificate (recommended)** — RSA certificates work, but ECDSA certificates produce
   smaller TLS handshakes which improve QUIC connection setup latency. Use your CA's ECDSA
   endpoint if available (e.g. `certbot --key-type ecdsa`).

5. **Explicit opt-in** — the flag must be set on every invocation; no existing operator sees any
   change without adding `--enable_http3` to their command or `enable_http3: true` to their
   YAML config.

### Usage

```bash
# CLI flag
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain erp.example.com \
  --port 8069 --cert_name erp.example.com --enable_http3
```

YAML configuration:

```yaml
My Odoo Server:
  config_template: odoo_ssl
  ip: 1.2.3.4
  domain: erp.example.com
  port: 8069
  cert_name: erp.example.com
  enable_http3: true
```

Both the CLI flag and the YAML key produce identical output.

### Supported templates

The following 17 browser-facing templates support `--enable_http3`:

| Template | Rationale |
|----------|-----------|
| `odoo_ssl` | ERP web UI, longpoll, mobile workforce |
| `flowise` | AI workflow UI, streaming responses |
| `n8n` | Workflow automation web UI |
| `nextcloud` | File sync clients + browser UI, large transfers |
| `guacamole` | Browser RDP/VNC — latency-sensitive |
| `kasm` | Browser VDI — latency-sensitive |
| `pgadmin` | Postgres admin UI (low traffic, harmless inclusion) |
| `portainer` | Docker management UI |
| `pwa` | Generic PWA shell (HTTP/3 is ideal for PWAs) |
| `code_server` | VSCode in browser, developer UX |
| `supabase` | Backend-as-a-service, mixed API + browser |
| `patchmon` | Patch-monitoring web UI |
| `static_ssl` | Static sites / file downloads — HTTP/3 lowers latency |
| `static_public_ssl` | Public static sites — HTTP/3 lowers latency |
| `qdrant` | REST port only — gRPC port stays HTTP/2 |
| `wordpress` | Public website and admin UI |
| `roundcube` | Webmail UI (PHP app, attachments up to 32M) |

### Excluded templates

The following 7 templates do not support `--enable_http3`. The tool rejects them with a clear
error message:

- `fast_report` — server-to-server PDF API, no browser traffic
- `mailpit` — dev SMTP test tool, internal-only
- `stalwart` — mail server API with long-lived push streams, not verified over QUIC
- `redirect` — HTTP-only, no TLS, no HTTP/3
- `redirect_ssl` — trivial 301 redirect, UDP/QUIC overhead not worth it
- `default_ssl_reject` — SNI catch-all that returns 444, no useful response body
- `odoo_http` — HTTP-only, no TLS

### Catch-all requirement

Any host running at least one HTTP/3-enabled vhost must also have the QUIC catch-all deployed.
Run `--setup_default` to install it:

```bash
sudo nginx-set-conf --setup_default
```

This extends the existing TCP SNI catch-all (`default_ssl_reject`) with a QUIC catch-all that
returns 444 for unknown SNI on UDP/443 — mirroring the lesson from the v1.10.0 incident for the
UDP surface. See [IP-bound Listen Directives](#ip-bound-listen-directives-v1110) for context on
why the catch-all matters.

### Manual migration (no bulk flag)

A bulk `--migrate_to_http3` flag is **not available** in this version. It is planned for v2
(`PROTO-V2-01`). To add HTTP/3 to an existing vhost, regenerate it individually:

```bash
sudo nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain erp.example.com \
  --port 8069 --cert_name erp.example.com --enable_http3
```

Regenerate each vhost one at a time, running `nginx -t` after each to catch issues early.

### IP Access Restrictions

nginx-set-conf supports optional IP-based access control to restrict access to your applications to specific IP addresses or CIDR blocks.

#### CLI Usage

```bash
# Restrict access to specific IPs
nginx-set-conf --config_template flowise \
  --ip 192.168.1.10 --domain secure.example.com --port 3000 \
  --cert_name secure.example.com \
  --allowed_ips "192.168.1.0/24,10.0.0.50,203.0.113.100"

# Multiple IP formats supported
nginx-set-conf --config_template odoo_ssl \
  --ip 10.0.0.5 --domain erp.company.com --port 8069 \
  --cert_name erp.company.com --pollport 8072 \
  --allowed_ips "192.168.0.0/16,10.0.0.0/8,172.16.0.0/12"
```

#### YAML Configuration

```yaml
# Example with IP restrictions
Secure Flowise:
  config_template: flowise
  ip: 192.168.1.10
  domain: secure-flowise.example.com
  port: 3000
  cert_name: secure-flowise.example.com
  allowed_ips: "192.168.1.0/24,10.0.0.50,203.0.113.100"

# Mixed authentication (IP + htaccess)
Odoo Production:
  config_template: odoo_ssl
  ip: 10.0.0.5
  domain: erp.company.com
  port: 8069
  cert_name: erp.company.com
  pollport: 8072
  auth_file: /etc/nginx/.htpasswd
  allowed_ips: "192.168.0.0/16,10.0.0.0/8"
```

#### Generated nginx Configuration

When `allowed_ips` is specified, the following directives are automatically added to your nginx configuration:

```nginx
server {
    listen 443 ssl;
    server_name secure.example.com;
    
    # IP restrictions
    allow 192.168.1.0/24;
    allow 10.0.0.50;
    allow 203.0.113.100;
    deny all;
    
    # ... rest of configuration
}
```

#### Supported IP Formats

- **Single IP**: `192.168.1.100`
- **CIDR notation**: `192.168.1.0/24`, `10.0.0.0/8`
- **IPv6**: `2001:db8::/32` (if supported by nginx)
- **Multiple entries**: Comma-separated list

#### Security Notes

- IP restrictions are applied at the server block level
- Restrictions work with both SSL and non-SSL templates
- Compatible with existing authentication (`auth_file`)
- Applied before location-specific rules
- Use `deny all` as final rule for security

#### MCP endpoint only (`wordpress`, v1.22.0)

`mcp_allowed_ips` (YAML) / `--mcp_allowed_ips` restricts just the WordPress MCP endpoint
`/wp-json/mcp/`; the rest of the site stays public. Other clients get 403. The list replaces
`allowed_ips` for that endpoint (nginx access rules of a location override the server block),
so with both set only `mcp_allowed_ips` decides who reaches it. Other templates reject the key.

```yaml
WordPress:
  config_template: wordpress
  ip: 203.0.113.10
  domain: www.example.com
  port: 8180
  cert_name: www.example.com
  mcp_allowed_ips: "192.0.2.20,198.51.100.0/24"
```

### Practical Usage Scenarios

#### Scenario 1: Consistency Check Before Deployment

```bash
# Check before deployment
nginx-set-conf --verify_config

# If inconsistencies found: Create backup
nginx-set-conf --backup_config
```

#### Scenario 2: Server Setup Adoption

```bash
# Backup current server configuration
nginx-set-conf --backup_config

# Verify result
nginx-set-conf --verify_config
```

#### Scenario 3: Fresh nginx Installation

```bash
# Check if all required files exist
nginx-set-conf --verify_config

# Write missing base configs (creates /etc/nginx/nginxconfig.io/ if needed)
nginx-set-conf --sync_config
```

### SSL Certificate Management

#### Create Let's Encrypt Certificate

```bash
certbot certonly --standalone --agree-tos --register-unsafely-without-email -d www.example.com
```

#### Install certbot on Debian/Ubuntu

```bash
apt-get install certbot
```

#### Create Authentication File

```bash
# Install htpasswd on Debian/Ubuntu
apt-get install apache2-utils
htpasswd -c /etc/nginx/.htaccess/.htpasswd-user USER
```

Set `auth_file` to that path. The file must be readable by the nginx worker.

**What the prompt covers on an Odoo vhost (since 1.19.4):** the whole vhost — `odoo_ssl` and
`odoo_http` place the directives at server level. Before 1.19.4 they sat in `location /` only, so
`/web/static/`, `/web/image/` and every URL ending in `.pdf` skipped the prompt; regenerate such a
vhost after updating. `/websocket` is exempt on purpose: Safari sends no basic credentials on a
WebSocket handshake, and the endpoint needs a valid Odoo session anyway. Basic auth in front of
Odoo also locks out everything that calls it without a browser — payment callbacks, webhooks, API
clients, the mobile app.

### Nginx Template Settings

You can download our optimized settings:
- [nginx.conf](https://rm.ownerp.io/staff/nginx.conf)
- [nginxconfig.io.zip](https://rm.ownerp.io/staff/nginxconfig.io.zip)

Based on [https://www.digitalocean.com/community/tools/nginx](https://www.digitalocean.com/community/tools/nginx)

### Technical Details

#### Hash-based Verification
- SHA256 hashes for precise file comparisons
- Detection of content, size, and modification time
- Robust error handling for access problems

#### Secure Synchronization
- Explicit user confirmation before overwrites
- Automatic directory creation
- Detailed logging information
- Rollback possibility through backup system

#### Flexible Path Configuration
- Customizable local paths (default: `yaml_examples/`)
- Configurable server paths (default: `/etc/nginx/`)
- Support for different nginx installations

### Advanced Usage

#### Combined Commands
```bash
# Backup + Verification in one workflow
nginx-set-conf --backup_config && nginx-set-conf --verify_config
```

#### Combining with Other Options
```bash
# Verification with Dry-Run
nginx-set-conf --verify_config --dry_run
```

### Troubleshooting

#### Common Issues

1. **Permission denied**: Ensure user has write permissions for `/etc/nginx/`
2. **Missing directories**: Tool automatically creates missing directories
3. **Backup storage full**: Remove old backups from `/var/backups/nginx_set_conf/`

#### Logging
All operations are logged to:
- Console: INFO level
- File: `/var/log/nginx_set_conf/nginx_set_conf.log` when run as root, else `./nginx_set_conf.log` — 1 MB rotation, 3 backups, **mode 0600** (owner only; the log holds domains, IPs and executed commands)

### Development & Testing

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=nginx_set_conf
```

The test suite includes 104 tests covering validators, utils, and templates.

### Security Aspects

- **No automatic changes**: All changes require explicit confirmation
- **Backup-first approach**: Backup recommended before configuration changes
- **Granular control**: Individual files can be identified and handled
- **Error handling**: Robust handling of permission and access problems
- **Input validation**: All parameters (IP, domain, port, paths) are validated before use
- **Shell injection prevention**: No `os.system` calls, safe subprocess handling
- **Structured logging**: Consistent logging instead of debug prints

### License

This project is licensed under the terms of the **AGPLv3** license.

---

## 🇩🇪 Deutsche Version

Eine einfache Python-Bibliothek, die bei der Erstellung von nginx-Konfigurationen für verschiedene Docker-basierte Anwendungen mit nginx als Reverse-Proxy hilft, einschließlich erweiterten Konfigurationsverifikations- und Synchronisationsfunktionen.

### Funktionen

- **Template-basierte Konfiguration**: Unterstützung für 15+ vorgefertigte Templates
- **SSL/TLS-Unterstützung**: Automatische Let's Encrypt Integration
- **IPv6-Unterstützung**: `--ip` und `--backend_ip` Parameter akzeptieren sowohl IPv4- als auch IPv6-Adressen mit automatischer Bracket-Formatierung
- **Backend-IP-Konfiguration**: Optionaler `--backend_ip` Parameter für Nicht-Localhost-Backends (Standard: 127.0.0.1)
- **IP-Zugriffsbeschränkungen**: Optionale IP-Whitelist/Blacklist Funktionalität
- **Eingabevalidierung**: Umfassende Validierung für IP, Domain, Port, Zertifikat und Template-Parameter
- **Sicherheitshärtung**: Shell-Injection-Prävention, spezifische Ausnahmebehandlung, strukturiertes Logging
- **Konfigurationsverifikation**: Konsistenzprüfung zwischen lokalen und Server-Dateien
- **Interaktive Synchronisation**: Synchronisation von Konfigurationen zwischen lokal und Server
- **Backup-Funktionalität**: Automatische Sicherung von Server-Konfigurationen
- **Dry-Run-Modus**: Konfigurationen testen ohne Änderungen anzuwenden
- **PDF MIME-Type-Optimierung**: Verbesserte PDF-Behandlung für Odoo-Anwendungen
- **IP-gebundene listen-Direktiven** (v1.11.0+): Templates binden `listen` an den `--ip`-Wert, was sowohl DNS-Parse-Fehler (Hostname-bound) als auch SNI-Fallback-Leaks (Wildcard) vermeidet
- **Intranet-Unterstützung**: Optional Wildcard-Listen via `--disable_domain_listen` für interne Netzwerke ohne stabile öffentliche IP

### Installation

#### Anforderungen

- Python (>= 3.10)
- click (>= 8.2.1)
- PyYAML (>= 6.0.2)

Verwenden Sie den Paketmanager [pip](https://pip.pypa.io/en/stable/) zur Installation von nginx-set-conf:

```bash
pip install nginx-set-conf

# Oder mit uv
uv pip install nginx-set-conf
```

### Verwendung

#### Grundlegende Verwendung

Seit v1.19.0 ist das Tool in Unterkommandos gegliedert. `nginx-set-conf --help` zeigt nur die Befehle, `nginx-set-conf BEFEHL --help` die Optionen eines Befehls.

```bash
nginx-set-conf --help                 # Übersicht der Befehle
nginx-set-conf deploy --help          # alle Deploy-Optionen, gruppiert
nginx-set-conf --config_path=/root/docker-builds/ngx-conf   # Standardaufruf auf dem Server
```

| Befehl | Zweck |
|---|---|
| `deploy` | vHost-Konfigurationen erzeugen (YAML-Ordner oder Optionen), `nginx -t`, reload |
| `wizard` | YAML-Dateien für vHosts Schritt für Schritt anlegen, danach auf Wunsch deployen |
| `show TEMPLATE` | Template anzeigen, ohne es anzuwenden |
| `templates` | Verfügbare Templates auflisten |
| `verify` | Basis-Konfigurationen auf dem Server mit den eingebetteten vergleichen |
| `sync [--force]` | Eingebettete Basis-Konfigurationen auf den Server schreiben (mit Backup) |
| `backup` | Aktuelle nginx-Konfiguration sichern |
| `setup-default` | Catch-all für unbekannte SNI installieren (`00-default.conf`) |
| `migrate` | Hostname-gebundene listen-Direktiven auf Wildcard umschreiben |

Die reine Flag-Form früherer Versionen funktioniert unverändert weiter: `--config_path=…`, `--verify_config`, `--sync_config --force`, `--backup_config`, `--setup_default`, `--migrate_to_wildcard` und `--show_template` werden an den passenden Befehl weitergeleitet. Einzige Änderung: `nginx-set-conf` ohne Argument zeigt jetzt die Übersicht; die interaktive Abfrage startet mit `nginx-set-conf deploy`.

#### Unterstützte Templates

- `code_server` - Code-Server mit SSL
- `default_ssl_reject` - Default-`server_name _` Catch-all, das unbekannte SNI schließt (Installation via `--setup_default`)
- `fast_report` - FastReport mit SSL
- `flowise` - Flowise AI mit SSL/HTTP2
- `guacamole` - Apache Guacamole mit SSL/HTTP2 und WebSocket
- `kasm` - Kasm Workspaces mit SSL/HTTP2
- `mailpit` - Mailpit mit SSL/HTTP2
- `n8n` - n8n mit SSL/HTTP2
- `nextcloud` - NextCloud mit SSL
- `odoo_http` - Odoo nur HTTP
- `odoo_ssl` - Odoo mit SSL
- `pgadmin` - pgAdmin4 mit SSL
- `portainer` - Portainer mit SSL
- `pwa` - Progressive Web App mit SSL
- `qdrant` - Qdrant Vektordatenbank mit SSL/HTTP2 und gRPC
- `redirect` - Domain-Weiterleitung ohne SSL
- `redirect_ssl` - Domain-Weiterleitung mit SSL
- `roundcube` - Roundcube-Webmail (Docker, Apache-Image) mit SSL/HTTP2: Upload-Limit 32M für Anhänge, 300 s Proxy-Timeouts, robots.txt-Sperre, optional Basic-Auth. Passt zu `stalwart`: Roundcube spricht IMAP/SMTP direkt mit dem Mailserver, nginx liefert nur die Web-Oberfläche. `ROUNDCUBEMAIL_UPLOAD_MAX_FILESIZE` muss unter dem Proxy-Limit bleiben
- `stalwart` - Stalwart-Mailserver (WebUI, JMAP, CalDAV/CardDAV) mit SSL/HTTP2: ungepuffert, genau ein `X-Forwarded-For`-Eintrag, lange Timeouts, kein Upload-Limit am Proxy, kein Basic-Auth. Stalwart braucht `STALWART_PUBLIC_URL=https://<domain>` und als Client-IP-Quelle `xForwardedFor` mit einem Hop; `autoconfig.`, `autodiscover.` und `mta-sts.` sind weitere Einträge mit gleichem Template und Port
- `supabase` - Supabase Datenbankserver mit SSL/HTTP2
- `wordpress` - WordPress im Docker-Container (offizielles Image, Apache-Variante) mit SSL/HTTP2: Rate-Limit für den Login, gesperrtes `xmlrpc.php` und kein PHP in Uploads, MCP-Endpunkt `/wp-json/mcp/` ohne Pufferung mit langen Timeouts, Browser-Cache für statische Dateien. Die Domain ohne `www` leitet ein `redirect_ssl`-Eintrag darauf um

#### Konfigurationsverwaltungsoptionen

- `--verify_config` - Prüfen ob benötigte nginx Konfigurationsdateien existieren
- `--backup_config` - Backup der aktuellen Server-Konfiguration erstellen
- `--migrate_to_wildcard` - Atomische Umschreibung hostname-gebundener listen-Direktiven (siehe unten)
- `--setup_default` - Default_server-Catch-all für unbekannte SNI installieren (siehe unten)

#### YAML-Assistent (v1.20.0)

`nginx-set-conf wizard` legt die YAML-Dateien für dich an. Du wählst ein Template aus einer Liste (Pfeiltasten, Tippen filtert) und beantwortest nur die Fragen, die dieses Template braucht: die Ports bei Odoo, den gRPC-Port bei Qdrant, die Zieldomain bei einer Weiterleitung, das Dokumentverzeichnis bei statischen Seiten. Die Server-IP ist vorausgefüllt, als Zertifikatsname ist die Domain vorgeschlagen, und die üblichen Ports sind voreingestellt. Jede Eingabe wird sofort mit derselben Prüfung wie beim Deploy kontrolliert. Selten gebrauchte Einstellungen (Backend-IP, Basic Auth, IP-Allowlist, HTTP/3, Wildcard-Listen) erscheinen nur, wenn du sie anforderst.

Vor dem Speichern siehst du eine Zusammenfassung. *Save to `<domain>.yaml`* schreibt den vHost in eine eigene Datei in `/root/docker-builds/ngx-conf` (änderbar mit `--config_path`). *Save to a file with a name of your choice…* fragt nach einem einfachen Dateinamen wie `demo-kpi` (`.yaml` wird ergänzt). Sollen mehrere Instanzen zusammenbleiben — etwa drei Odoo-Container —, speicherst du die erste so und wählst für die weiteren *Add to …*: Das Menü bietet die in diesem Lauf gespeicherten Dateien an und über *Add to another file in the folder…* jede andere vHost-Datei im Ordner. Eine Datei, die schon vHosts enthält, wird nie überschrieben: Eine neue Domain wird angehängt, ein Eintrag für dieselbe Domain ersetzt. *Change answers* fragt denselben vHost mit deinen Antworten vorbelegt erneut ab; gespeichert wird erst, wenn du eine Datei wählst. Existiert die Domain im Ordner schon, warnt der Assistent. Danach wählst du *Add another vhost*, *Finish* oder *Cancel*. *Finish* zeigt die neuen Dateien und fragt, ob sie gleich deployt werden sollen — nur diese Dateien, mit dem üblichen Pre-flight, `nginx -t` und Reload. Ctrl-C verwirft nur den gerade eingegebenen vHost; bereits gespeicherte Dateien bleiben erhalten.

```bash
nginx-set-conf wizard                    # Dateien landen in /root/docker-builds/ngx-conf
nginx-set-conf wizard --dry_run          # der optionale Deploy am Ende ändert nichts
```

### IP-gebundene listen-Direktiven (v1.11.0)

**Default-Verhalten** (seit v1.11.0): Templates erzeugen
`listen <ip>:80;` / `listen <ip>:443 ssl;`, wobei `<ip>` der über `--ip`
übergebene Wert ist. IPv6-Adressen werden automatisch in eckige Klammern
gesetzt (`listen [2001:db8::1]:443 ssl;`). Der `server_name` nutzt weiterhin
die Domain für SNI-Routing — geändert wurde ausschließlich das Listen-Binding.

**Warum das der Default ist**:
1. **Keine DNS-Auflösung beim Config-Parse** — nginx bricht nicht mehr bei
   transienten DNS-Fehlern der `--domain` ab. Das war die Ursache der
   nächtlichen Ausfälle in v1.9.x/v1.10.2.
2. **Kein SNI-Fallback auf das falsche Zertifikat** — da der Socket an eine
   spezifische Schnittstelle gebunden ist, kann nginx nicht mehr stillschweigend
   den ersten geladenen server-Block als Fallback für unbekannte SNI wählen.
   Das war die Ursache des SSL-Cert-Mismatch-Incidents am 21.04.2026.

#### Optional: Wildcard-Listen via `--disable_domain_listen`

Für Intranet-Systeme ohne stabile öffentliche IP oder wenn explizit ein
Wildcard-Listen-Socket (`0.0.0.0:443`) gewünscht ist, den Flag pro Aufruf
setzen:

```bash
nginx-set-conf --config_template odoo_ssl --domain ... --disable_domain_listen
```

**Warnung**: Wildcard-Listens ohne expliziten `default_server` liefern
falsche Zertifikate über SNI-Fallback aus. Immer zuerst `default_ssl_reject`
via `--setup_default` deployen.

#### Optional: Bulk-Migration alter hostname-gebundener Installationen

Bestehende Systeme mit dem v1.9.x / v1.10.2 Default
(`listen <domain>:443 ssl;`) lassen sich atomisch auf Wildcard umstellen
(empfohlener Pfad: einfach mit v1.11.0-Templates neu generieren — dieses
Tool ist für Massen-Rewrites serverseitig):

```bash
# 1. Backup von /etc/nginx (optional, aber empfohlen)
sudo nginx-set-conf --backup_config

# 2. Atomische Umschreibung aller hostname-gebundenen listen-Direktiven in
#    /etc/nginx/conf.d — mit Zeitstempel-Backup, nginx -t und Rollback bei Fehler.
sudo nginx-set-conf --migrate_to_wildcard

# 3. Default_server-Catch-all installieren (funktioniert nur auf Wildcard-Listens)
sudo nginx-set-conf --setup_default

# 4. Reload
sudo systemctl reload nginx
```

**Nicht mischen!** Ein halb-migrierter Host — einige Configs auf
`listen <domain>:443 ssl;`, andere auf `listen 443 ssl;` — führt dazu,
dass nginx beim SNI-Routing für unbekannte server_names das falsche
TLS-Zertifikat ausliefert. Genau dieser Produktions-Incident war der Anlass
für v1.10.2. Entweder atomisch migrieren oder auf dem v1.11.0-IP-bound-Default
bleiben.

### Beispiele

#### Grundkonfiguration

```bash
# Verwendung von Konfigurationsdatei
nginx-set-conf --config_path server_config

# Direkte Konfiguration
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --pollport 8072

# Benutzerdefinierter Zielpfad
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --target_path /tmp/nginx-test

# Dry-Run-Modus
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --dry_run
```

**Ein ungültiger Eintrag im YAML-Ordner wird übersprungen, statt den Lauf abzubrechen (seit 1.19.6).**
Fehlt einem Eintrag `domain`, `ip` oder `config_template` oder enthält er einen fehlerhaften Wert
(etwa einen Port wie `80 ` oder einen Zeilenumbruch am Ende), wird er mit einer `ERROR:`-Zeile
übersprungen. Die übrigen Einträge werden ausgerollt und nginx wird wie gewohnt neu geladen.
Danach endet der Lauf mit `Error: N vhost(s) skipped: …` und Exit-Code 1 (seit 1.19.7; 1.19.6 endete
noch mit 0). Vor 1.19.6 brach ein solcher Eintrag den Lauf ab, nachdem die vorherigen vHosts bereits
geschrieben waren.

**Ein/Aus-Schlüssel verstehen Wörter, nicht nur YAML-Booleans (seit 1.19.7).** `enable_http3` und
`disable_domain_listen` nehmen `true`/`false`, `yes`/`no`, `on`/`off` oder `1`/`0` an, mit oder ohne
Anführungszeichen. Vor 1.19.7 galt ein in Anführungszeichen geschriebenes `"false"` als eingeschaltet.
Jeder andere Wert überspringt den Eintrag.

#### Template-Vorschau

```bash
# Template-Konfiguration anzeigen
nginx-set-conf --config_template odoo_ssl --show_template

# Qdrant-Template anzeigen
nginx-set-conf --config_template qdrant --show_template
```

#### Erweiterte Beispiele

```bash
# Qdrant mit gRPC-Unterstützung
nginx-set-conf --config_template qdrant --ip 1.2.3.4 --domain vector.example.com --port 6333 --grpcport 6334 --cert_name vector.example.com

# Flowise AI Server
nginx-set-conf --config_template flowise --ip 1.2.3.4 --domain flowise.example.com --port 3000 --cert_name flowise.example.com

# Supabase Datenbankserver
nginx-set-conf --config_template supabase --ip 1.2.3.4 --domain supabase.example.com --port 8000 --cert_name supabase.example.com
```

#### IPv6-Unterstützung

Die Parameter `--ip` und `--backend_ip` akzeptieren sowohl IPv4- als auch IPv6-Adressen. IPv6-Adressen werden automatisch mit Klammern in der generierten nginx-Konfiguration formatiert:

```bash
# IPv6-Loopback als Backend
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --backend_ip ::1

# Vollständige IPv6-Backend-Adresse
nginx-set-conf --config_template flowise --ip 1.2.3.4 --domain flowise.example.com --port 3000 --cert_name flowise.example.com --backend_ip 2001:db8::1
```

Generierte nginx-Konfiguration mit IPv6:

```nginx
proxy_pass http://[::1]:8069;
```

#### Backend-IP-Konfiguration

Der `backend_ip` Parameter steuert die IP-Adresse in den `proxy_pass`-Direktiven. Standardmäßig ist er `127.0.0.1` (localhost), was für Docker-Container auf Loopback korrekt ist.

```bash
# Standard: proxy_pass nutzt 127.0.0.1 (kein --backend_ip nötig)
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com

# IPv6-Loopback-Backend
nginx-set-conf --config_template odoo_ssl --ip 1.2.3.4 --domain www.example.com --port 8069 --cert_name www.example.com --backend_ip ::1

# Remote-Backend
nginx-set-conf --config_template flowise --ip 1.2.3.4 --domain flowise.example.com --port 3000 --cert_name flowise.example.com --backend_ip 192.168.1.50
```

YAML-Konfiguration:

```yaml
# Standard: kein backend_ip nötig (nutzt 127.0.0.1)
Mein Odoo Server:
  config_template: odoo_ssl
  ip: 1.2.3.4
  domain: app.example.com
  port: 11000
  cert_name: app.example.com

# IPv6-Loopback-Backend
Mein IPv6 Service:
  config_template: flowise
  ip: 1.2.3.4
  domain: app.example.com
  port: 3000
  cert_name: app.example.com
  backend_ip: "::1"
```

> **Hinweis:** Der `ip`-Parameter ist die öffentliche Server-IP (in auskommentierten Upstream-Blöcken). Der `backend_ip`-Parameter ist die Adresse, auf der die Anwendung tatsächlich lauscht (in `proxy_pass`).

### Konfigurationsverifikation

#### 1. Konfigurationsdatei-Prüfung (`--verify_config`)

Die drei Basis-Konfigurationsdateien auf dem Server mit den im Tool eingebetteten Versionen vergleichen (SHA256). Ändert nichts:

```bash
nginx-set-conf --verify_config
```

**Geprüfte Dateien:**
- `/etc/nginx/nginx.conf`
- `/etc/nginx/nginxconfig.io/general.conf`
- `/etc/nginx/nginxconfig.io/security.conf`

**Ausgabe:**
- ✓ CONSISTENT: Datei auf dem Server entspricht der eingebetteten Version
- ✗ INCONSISTENT: Datei weicht ab oder fehlt, mit Begründung
- Serverpfad und Größe, eingebettete Größe sowie eine Zusammenfassung (`n/3 files consistent`)

#### 2. Konfigurationsbackup (`--backup_config`)

Automatische Backups der aktuellen Server-Konfiguration erstellen:

```bash
nginx-set-conf --backup_config
```

**Backup-Funktionen:**
- Zeitstempel-basierte Backup-Ordner: `/var/backups/nginx_set_conf/nginx_config_backup_YYYYMMDD_HHMMSS` (Rechte 0700, Symlinks werden abgelehnt)
- Vollständige Sicherung von `/etc/nginx/nginx.conf`
- Rekursive Sicherung des `nginxconfig.io/` Verzeichnisses
- Logging aller Backup-Operationen

#### 3. Automatische Pre-Flight-Prüfung (v1.16.0)

Jedes echte Deployment (einzelne Domain, YAML-Batch oder interaktiv) führt nun
vor dem Schreiben des neuen vhosts automatisch eine **Pre-Flight-Prüfung** durch.
Sie vergleicht die drei verwalteten Basis-Dateien (`nginx.conf`, `general.conf`,
`security.conf`) mit den eingebetteten Templates und korrigiert Abweichungen
selbsttätig:

1. Erkennt Abweichungen per SHA256-Vergleich
2. Legt ein Backup des aktuellen Stands an
3. Synchronisiert nur die abweichende(n) Datei(en) aus den Embedded-Templates
4. Validiert mit `nginx -t` — bei Fehler Rollback aus dem Backup und Abbruch des
   Deployments (atomar: keine Netto-Änderung)

Damit wird nie eine neue Domain auf einer kaputten Basis ausgerollt. Die Prüfung
ist **immer aktiv** (kein Opt-out) und wird nur bei `--dry_run` übersprungen.

> **Warum das für Odoo 19 wichtig ist:** Eine `security.conf` mit einer
> Content-Security-Policy, die Skripte **ohne `'unsafe-eval'`** einschränkt,
> blockiert die OWL-Template-Kompilierung von Odoo 19 — die Login-/Website-Seite
> bleibt leer. Das eingebettete Template liefert diese CSP-Zeile auskommentiert
> aus; die Pre-Flight-Prüfung heilt einen abgedrifteten Server beim nächsten
> Domain-Deploy von selbst. Wird je wieder eine nginx-CSP aktiviert, MUSS sie für
> Odoo `'unsafe-eval'` enthalten.

### Praktische Anwendungsszenarien

#### Szenario 1: Konsistenzprüfung vor Deployment

```bash
# Vor dem Deployment prüfen
nginx-set-conf --verify_config

# Bei Inconsistenzen: Backup erstellen
nginx-set-conf --backup_config
```

#### Szenario 2: Server-Setup übernehmen

```bash
# Aktuelle Server-Konfiguration sichern
nginx-set-conf --backup_config

# Ergebnis überprüfen
nginx-set-conf --verify_config
```

#### Szenario 3: Neue nginx Installation prüfen

```bash
# Prüfen ob alle Dateien vorhanden sind
nginx-set-conf --verify_config

# Fehlende Basis-Konfigurationen schreiben (legt /etc/nginx/nginxconfig.io/ bei Bedarf an)
nginx-set-conf --sync_config
```

### SSL-Zertifikatsverwaltung

#### Let's Encrypt Zertifikat erstellen

```bash
certbot certonly --standalone --agree-tos --register-unsafely-without-email -d www.example.com
```

#### certbot auf Debian/Ubuntu installieren

```bash
apt-get install certbot
```

#### Authentifizierungsdatei erstellen

```bash
# htpasswd auf Debian/Ubuntu installieren
apt-get install apache2-utils
htpasswd -c /etc/nginx/.htaccess/.htpasswd-user USER
```

Diesen Pfad als `auth_file` eintragen. Die Datei muss für den nginx-Worker lesbar sein.

**Was die Abfrage bei einem Odoo-vHost abdeckt (seit 1.19.4):** den ganzen vHost — `odoo_ssl` und
`odoo_http` setzen die Anweisungen auf Server-Ebene. Vor 1.19.4 standen sie nur in `location /`,
sodass `/web/static/`, `/web/image/` und jede Adresse auf `.pdf` ohne Abfrage erreichbar waren;
einen solchen vHost nach dem Update neu erzeugen. `/websocket` ist absichtlich ausgenommen: Safari
schickt beim WebSocket-Aufbau keine Basic-Zugangsdaten, und der Endpunkt verlangt ohnehin eine
gültige Odoo-Sitzung. Basic Auth vor Odoo sperrt außerdem alles aus, was es ohne Browser aufruft —
Rückrufe von Zahlungsanbietern, Webhooks, API-Clients, die mobile App.

### Nginx-Template-Einstellungen

Sie können unsere optimierten Einstellungen herunterladen:
- [nginx.conf](https://rm.ownerp.io/staff/nginx.conf)
- [nginxconfig.io.zip](https://rm.ownerp.io/staff/nginxconfig.io.zip)

Basierend auf [https://www.digitalocean.com/community/tools/nginx](https://www.digitalocean.com/community/tools/nginx)

### Technische Details

#### Hash-basierte Verifikation
- SHA256-Hashes für präzise Dateivergleiche
- Erkennung von Inhalt, Größe und Änderungszeit
- Robuste Fehlerbehandlung bei Zugriffsproblemen

#### Sichere Synchronisation
- Explizite Benutzerbestätigung vor Überschreibungen
- Automatische Verzeichniserstellung
- Detaillierte Logging-Informationen
- Rollback-Möglichkeit durch Backup-System

#### Flexible Pfad-Konfiguration
- Anpassbare lokale Pfade (Standard: `yaml_examples/`)
- Konfigurierbare Server-Pfade (Standard: `/etc/nginx/`)
- Unterstützung für verschiedene nginx-Installationen

### Erweiterte Nutzung

#### Kombinierte Befehle
```bash
# Backup + Verifikation in einem Workflow
nginx-set-conf --backup_config && nginx-set-conf --verify_config
```

#### Mit anderen Optionen kombinieren
```bash
# Verifikation mit Dry-Run
nginx-set-conf --verify_config --dry_run
```

### Fehlerbehebung

#### Häufige Probleme

1. **Berechtigung verweigert**: Sicherstellen, dass der Benutzer Schreibrechte für `/etc/nginx/` hat
2. **Verzeichnisse fehlen**: Tool erstellt automatisch fehlende Verzeichnisse
3. **Backup-Speicher voll**: Alte Backups aus `/var/backups/nginx_set_conf/` entfernen

#### Logging
Alle Operationen werden geloggt in:
- Konsole: INFO-Level
- Datei: `/var/log/nginx_set_conf/nginx_set_conf.log` bei Ausführung als root, sonst `./nginx_set_conf.log` — Rotation bei 1 MB, 3 Sicherungen, **Rechte 0600** (nur Besitzer; das Log enthält Domains, IPs und ausgeführte Befehle)

### Entwicklung & Tests

```bash
# Tests ausführen
pytest

# Mit Coverage ausführen
pytest --cov=nginx_set_conf
```

Die Test-Suite umfasst 104 Tests für Validatoren, Utils und Templates.

### Sicherheitsaspekte

- **Keine automatischen Änderungen**: Alle Änderungen erfordern explizite Bestätigung
- **Backup-First-Ansatz**: Backup vor jeder Synchronisation empfohlen
- **Granulare Kontrolle**: Einzelne Dateien können identifiziert und behandelt werden
- **Fehlerbehandlung**: Robuste Behandlung von Permissions- und Zugriffsproblemen
- **Eingabevalidierung**: Alle Parameter (IP, Domain, Port, Pfade) werden vor Verwendung validiert
- **Shell-Injection-Prävention**: Keine `os.system`-Aufrufe, sichere Subprocess-Behandlung
- **Strukturiertes Logging**: Konsistentes Logging statt Debug-Prints

### Lizenz

Dieses Projekt ist unter den Bedingungen der **AGPLv3**-Lizenz lizenziert.