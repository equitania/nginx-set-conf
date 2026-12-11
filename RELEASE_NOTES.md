# RELEASE NOTES

## Version 1.24.1 (11.12.2026)

### Fixed

- **[FIX]** **`fast_report` now refuses `/App_Data/` with 404.** fr-api keeps its runtime data inside
  the web root (`wwwroot/App_Data`): the settings file with password hashes, JWT key and REST
  token, report data, logs and the data protection keys. Builds before 3.3.2 serve that folder to
  anyone through their static file handler, and the template passed every path to the backend, so
  each FastReport vhost generated with it exposed those files whenever an older build ran behind
  it. The new `location ^~ /App_Data/ { return 404; }` sits ahead of `location /` and protects
  every build, including old ones that will not get an update. Regenerate existing FastReport
  vhosts to pick it up, and treat the credentials of any instance that answered
  `GET /App_Data/settings/appsettings.json` with 200 as known: rotate them.

## Version 1.24.0 (29.11.2026)

### Added

- **[ADD]** **New template `roundcube` for Roundcube webmail.** For the Docker image
  `roundcube/roundcubemail:<version>-apache` with its HTTP port published on `127.0.0.1` (suggested
  port `8081`). It is an ordinary browser-facing app: forwarded headers so Roundcube knows it is
  served over HTTPS, 300 s proxy timeouts, `robots.txt` that disallows indexing, optional basic
  auth through `auth_file`, and `--enable_http3` is supported. The upload limit at the proxy is
  `32M`, which leaves room for base64/multipart overhead above Roundcube's own 25M attachment
  limit; keep `ROUNDCUBEMAIL_UPLOAD_MAX_FILESIZE` of the image below it.
- **[ADD]** **Pairs with the `stalwart` template.** Roundcube talks IMAP/SMTP to the mail host
  directly; nginx only serves the web UI, so a mail host needs one `stalwart` entry for the mail
  server and one `roundcube` entry for the webmail name.

### Changed

- **[CHG]** **An `auth_file` for a template without basic-auth support now logs a warning.** The
  vhost is still written, but without authentication; the run prints a yellow `WARNING:` line and
  logs a warning instead of the misleading "Set auth file" message. Affects templates that have no
  `#authentication` marker, such as `stalwart`.

## Version 1.23.0 (28.11.2026)

### Added

- **[ADD]** **New template `stalwart` for the Stalwart mail server.** Stalwart publishes the mail
  ports itself; the host nginx only proxies its HTTP listener (default `8080`, bound to
  `127.0.0.1`), which serves the admin WebUI, JMAP, CalDAV/CardDAV, the OAuth/OIDC discovery under
  `/.well-known/`, client autoconfiguration and the MTA-STS policy. Use `--config_template stalwart`
  with `--port 8080`.
- **[ADD]** **The client address reaches Stalwart as exactly one `X-Forwarded-For` entry.** The
  template sets the header to `$remote_addr` instead of appending to what the client sent, so a
  client cannot forge its address. On the Stalwart side set the client IP source to `xForwardedFor`
  with one hop and `STALWART_PUBLIC_URL=https://<domain>`.
- **[ADD]** **No buffering, long timeouts, no upload limit.** `proxy_buffering` and
  `proxy_request_buffering` are off so JMAP push (SSE/WebSocket) and large attachments pass straight
  through; send and read timeouts are one hour; `client_max_body_size 0` leaves size limits to
  Stalwart.
- **[ADD]** **HTTP/3 is not offered and basic auth is not available.** `--enable_http3` is rejected
  for `stalwart` (long-lived push streams, not verified over QUIC). The template has no
  `#authentication` marker on purpose, because a password prompt in front of it breaks mail
  clients; an `auth_file` given for it is ignored without a warning.
- **[ADD]** **Further names use the same template.** `autoconfig.<domain>`, `autodiscover.<domain>`
  and `mta-sts.<domain>` are served by additional entries with the template `stalwart` and the same
  port, each with its own certificate, as the tool always does.

## Version 1.22.1 (16.11.2026)

### Fixed

- **[FIX]** **A batch with several new certificates no longer leaves nginx stopped.** For every
  missing certificate nginx is stopped and started again, because `certbot --standalone` needs
  port 80. systemd counts these starts and refuses further ones once the unit's start limit is
  reached (`start-limit-hit`; five starts within the interval on a hardened unit). A run that
  requested ten certificates therefore ended with nginx down for every vhost on the host. The
  start limit is now cleared with `systemctl reset-failed nginx.service` before each start, and an
  error is logged if nginx still does not come back.
- **[FIX]** **A deploy that ends with nginx not running exits with status 1.** The result of the
  final `systemctl reload-or-restart nginx.service` was ignored, so the run above reported
  success. The run now fails with a message that names the two commands to bring nginx back. The
  vhost files are written and valid at that point; nothing is rolled back.

## Version 1.22.0 (05.11.2026)

### Added

- **[ADD]** **`mcp_allowed_ips` — restrict only the WordPress MCP endpoint.** YAML key
  `mcp_allowed_ips` or `--mcp_allowed_ips`: a comma-separated list of IPs/CIDR blocks. Only these
  clients reach `/wp-json/mcp/`, everyone else gets 403; the rest of the site stays public. It is
  checked like `allowed_ips`. The list replaces `allowed_ips` for that endpoint, because nginx
  access rules of a location override those of the server block. Templates without an MCP
  endpoint reject the key and skip the vhost. The wizard asks for it under the advanced options
  of a `wordpress` vhost.

## Version 1.21.0 (05.11.2026)

### Added

- **[ADD]** **New template `wordpress`** for WordPress in Docker (official image, Apache
  variant, published on `127.0.0.1:<port>`). It follows the other templates: IP-bound listen,
  certificate from certbot, the shared `security.conf` and `general.conf`, `#ip_restrictions`
  and server-wide basic auth. WordPress-specific parts:
  - `xmlrpc.php`, PHP files in `wp-content/uploads/` and `wp-config.php`/`readme.html`/
    `license.txt` answer 403.
  - `wp-login.php` is rate limited (10 requests/minute per client, burst 5, then 429).
  - The MCP endpoint `/wp-json/mcp/` (WordPress MCP Adapter) runs unbuffered with 300 s
    timeouts and its own rate limit. `/wp-json/` and the MCP endpoint switch basic auth off, so
    application passwords keep working when the site is behind basic auth.
  - Static files get `expires 30d` without an `add_header` of their own, so the security
    headers stay in effect.
  - Upload limit 64 MB, to match the PHP settings of the compose stack.
  - HTTP/3 capable (`enable_http3: true`).

  The bare domain is redirected to `www` with a `redirect_ssl` entry; see the example in
  `yaml_examples/server_config/config.yaml`. The wizard suggests port 8180.

### Changed

- **[CHG]** **Every rate-limit zone of a template gets its own name per vhost.** The deploy
  renamed every `limit_req_zone` of a vhost to the same `<template>_<domain>_ratelimit`, so a
  template with two zones would have failed `nginx -t`. The classic zone keeps that name; any
  further zone becomes `<template>_<domain>_<zone>`. Existing templates produce exactly the same
  output as before.

## Version 1.20.1 (29.10.2026)

### Changed

- **[CHG]** **The wizard can put several vhosts into one YAML file.** The save menu now offers
  *Save to `<domain>.yaml`*, *Save to a file with a name of your choice…* (a plain name such as
  `demo-kpi`, `.yaml` is added), *Add to …* for every file saved in this run, and *Add to
  another file in the folder…* for the vhost files already there. Several Odoo instances no
  longer need one file each.
- *Edit again* is now *Change answers (nothing saved)*. It asks the same vhost again; it never
  saved the previous one, which was easy to misread as "save and continue".
- The deploy offer at the end shows how many vhosts each file holds. Whole files are deployed,
  so vhosts already in a file the wizard added to are rebuilt as well.

### Fixed

- **[FIX]** **The wizard no longer overwrites a file that holds other vhosts.** Saving to an
  existing `<domain>.yaml` replaced the whole file, so other instances defined in it were lost.
  A new domain is now appended (comments stay); an entry for the same domain is replaced in
  place. A file without vhosts (for example `docker2update.yaml`) is never offered as a target.

## Version 1.20.0 (27.10.2026)

### Added

- **[ADD]** **`nginx-set-conf wizard` — create the YAML vhost files interactively.** Pick a
  template from an arrow-key list (type to filter) and answer only the questions that template
  needs: both ports for Odoo, the gRPC port for Qdrant, the target domain for a redirect, the
  document root for static sites. The questions are derived from the template's own placeholders,
  so a new template gets the right ones automatically. The server IP is pre-filled, the
  certificate name defaults to the domain and the usual ports are suggested; every answer is
  checked with the deploy's validation as it is typed. Backend IP, basic auth, IP allow-list,
  HTTP/3 and wildcard listen are asked only on request.
- Each vhost is saved as `<domain>.yaml` in `/root/docker-builds/ngx-conf` (`--config_path` to
  change it), after a summary with *Save*, *Edit again* or *Discard*. The wizard warns when the
  file exists or another YAML in the folder already defines the domain. *Add another vhost*
  keeps template and IP; *Finish* asks whether to deploy the new files right away — only those
  files, with pre-flight, `nginx -t` and reload as usual (`--dry_run` and `--target_path` apply).
  Ctrl-C discards only the vhost being entered.
- New dependency: `questionary`.
- `parse_yaml_folder()` takes an optional `only_files` list; the deploy uses it for the files
  the wizard wrote.

### Fixed

- **[FIX]** **HTTP-only vhosts (`redirect`, `odoo_http`) were skipped on a real deploy.** Every
  deploy without `cert_key` asked certbot for `cert_name`, also for templates that use no
  certificate. Without a `cert_name` — as in the YAML examples for these two templates — certbot
  got an empty name, failed, and the vhost was not written (`Skipping …: no certificate`). With a
  `cert_name`, nginx was stopped for certbot and a certificate was fetched that nothing used.
  certbot now runs only for templates that reference a certificate. `--dry_run` never showed the
  problem, because it does not call certbot.

## Version 1.19.7 (16.10.2026)

### Fixed

- **[FIX]** **A deploy that skipped vhosts still exited with 0.** Since 1.19.6 an invalid entry is
  skipped instead of aborting the batch, but a script running
  `nginx-set-conf --config_path=...` could not tell. After the remaining vhosts are deployed and
  nginx is reloaded, the run now ends with `Error: N vhost(s) skipped: <entry> (<domain>), …` and
  exit code 1. This covers invalid input, a missing template and a failed certificate, in the
  YAML batch, the single call and the interactive prompt, for both the `deploy` subcommand and
  the flag-only form. A dry run reports skipped entries the same way.
- **[FIX]** **A failed base-config pre-flight exited with 0.** The deploy was aborted correctly,
  but the exit code said success. It is now 1, with the message
  `Pre-flight base-config check failed — deploy aborted, no vhost was written.`
- **[FIX]** **`enable_http3: "false"` switched HTTP/3 on.** The on/off keys `enable_http3` and
  `disable_domain_listen` were used as read, so any non-empty string — including a quoted
  `"false"` or `"no"` — counted as on. They now accept `true`/`false`, `yes`/`no`, `on`/`off` and
  `1`/`0`, quoted or not and in any case. Any other value skips the entry with an error instead
  of being guessed.

## Version 1.19.6 (16.10.2026)

### Fixed

- **[FIX]** **One bad entry in a YAML batch aborted the whole deploy halfway.** A missing `domain`,
  `ip` or `config_template` key raised `KeyError`, and a number where text is expected (for example
  `cert_name: 12345`) raised `TypeError`. The run stopped after the earlier vhosts were already
  written, before `nginx -t` and the reload, so the next nginx restart loaded a half-applied state.
  Every YAML field is now read as text; a missing or invalid value skips that one entry with an
  error, and the remaining entries are deployed and nginx is reloaded as usual.
- An empty YAML key such as `cert_key:` was turned into the text `None`. It is now treated as empty.
- **[FIX]** **Input validation accepted a trailing newline.** Domain, certificate, key, auth-file
  and root paths were checked with a pattern that also matched before a final line break, so
  `example.com` followed by a newline passed and the newline went into the generated config. Ports
  now have to be plain digits; `" 80"`, `"1_0"` or full-width digits are rejected. Such configs
  were already refused by `nginx -t`, so no directive could be injected — the error now shows up
  at validation, naming the field.
- **[FIX]** **Config files are written atomically.** Vhosts, `00-default.conf` and the synced base
  configs (`nginx.conf`, `general.conf`, `security.conf`) are written to a temporary file in the
  same directory and then renamed over the target. A crash or full disk mid-write no longer leaves
  a truncated config that keeps nginx from starting. The mode of an existing file is kept, a
  symlinked target stays a symlink.

### Tests

- The deploy sequence (start → base-config pre-flight → vhosts → `nginx -t` →
  `reload-or-restart`) is now covered by tests, including the abort paths. Two template tests that
  were still marked as expected failures although the underlying change had long landed now count
  as regular tests again.

## Version 1.19.5 (16.10.2026)

### Fixed

- **[FIX]** **A deploy that created a new certificate left nginx stopped — every vhost on the host
  went offline.** For a missing Let's Encrypt certificate, `deploy` stops nginx so that
  `certbot --standalone` can use port 80, but never started it again. The final
  `systemctl reload` is refused by systemd on a stopped unit ("Unit cannot be reloaded because it
  is inactive"), so the run ended with nginx down although certbot had succeeded. nginx is now
  started again right after certbot, also when certbot fails.
- The final step uses `systemctl reload-or-restart`: it still reloads a running nginx gracefully,
  but starts one that is not running.
- A failed certbot run is logged as an error naming the domain and pointing to
  `/var/log/letsencrypt/letsencrypt.log`. Before, its outcome was only visible in the debug log and
  the deploy reported "Certificate created" either way.
- **[FIX]** **One domain without a certificate could take the whole host offline.** The vhost was
  written before certbot ran. When certbot failed (DNS not yet pointing at the host, rate limit),
  the new vhost referenced a missing certificate, `nginx -t` failed and nginx could not start.
  Certificates are now obtained first; if certbot fails, that vhost is skipped with an error and
  the remaining vhosts are deployed as usual.

## Version 1.19.4 (30.09.2026)

### Fixed

- **[FIX]** **`odoo_ssl` / `odoo_http`: basic auth left most of the vhost open.** With `auth_file`
  set, the `auth_basic` lines were placed inside `location /` only. The templates' other locations
  do not inherit from it, so `/web/static/`, `/web/image/` and every URL ending in `.pdf`
  (attachments under `/web/content/…`) were proxied to Odoo without the password prompt — the
  same defect 1.19.2 fixed in `static_public_ssl`. The `#authentication` marker now sits at server
  level, so the credentials apply to the whole vhost. **Regenerate affected vhosts after updating**
  (`nginx-set-conf --config_path=…`); a vhost generated before 1.19.4 keeps the gap until then.
- **`/websocket` is deliberately exempt** (`auth_basic off;`). Safari does not send basic
  credentials on a WebSocket handshake, so Odoo's bus (notifications, discuss) would fail there;
  the endpoint only answers a valid Odoo session. The line is harmless on vhosts without
  `auth_file`.
- The inserted `auth_basic` lines follow the indentation of the `#authentication` marker instead
  of a fixed eight spaces.

## Version 1.19.3 (29.09.2026)

### Fixed

- **[FIX]** **`--config_path` crashed on folders holding other tools' YAMLs.** Pointed at a home
  directory, the batch deploy read `docker2update.yaml` or `container2backup.yaml` as vhost
  definitions and aborted with `TypeError: list indices must be integers or slices, not str`.
  Only entries that are mappings with a `config_template` are deployed now; every other file or
  key is skipped with a warning that names it.
- **[FIX]** **Pre-flight failed on hosts running Debian's own nginx package.** The embedded
  `nginx.conf` sets `user nginx;`, a user only the nginx.org package creates. On Debian 13 with
  the distro package, `nginx -t` failed with `getpwnam("nginx") failed` and the pre-flight rolled
  back on every deploy. When `nginx` is missing and `www-data` exists, the template is written
  and verified with `user www-data;`. With neither user present the template stays unchanged, and
  the pre-flight now names the missing user and the `useradd` command that creates it.

## Version 1.19.2 (25.09.2026)

### Added

- **[ADD]** **Agent capability card.** `usage/AGENT.md` describes every command, the templates,
  recipes and guardrails in a dense English form for LLM agents. `nginx-set-conf capability-card`
  prints it from the installed tool with the live version; the wheel bundles it as
  `nginx_set_conf/data/AGENT.md`, an editable install reads it from the repo.

### Fixed

- **[FIX]** **`static_public_ssl`: basic auth left direct file URLs open.** With `auth_file` set,
  the `auth_basic` lines were placed inside `location /` only. The template's regex locations for
  `*.html`, `*.md`, `/pdf/*.pdf`, `/index.html` and `llms(-full).txt` do not inherit from
  `location /`, so only clean URLs such as `/page` asked for a password — `/page.html` or
  `/page.md` were served without one. The `#authentication` marker now sits at server level in the
  HTTPS block, so the credentials apply to every location. Regenerate affected vhosts after
  updating. A new test asserts that no location carries its own `auth_basic` and that the
  directive precedes the first location.

## Version 1.19.1 (24.09.2026)

### Fixed

- **[FIX]** **The log file was world-readable.** It records every domain, IP, certificate path and
  executed command, and was created with the process umask — `0644` on a typical host, so any local
  user could read `/var/log/nginx_set_conf/nginx_set_conf.log`. A new `PrivateRotatingFileHandler`
  opens every log file with `0600`, also the fresh file after each rollover, and tightens a file an
  older version left with wider permissions when it opens it. A new log directory is created with
  `0700`; an existing one keeps its mode, which is harmless now that the files inside are private.
  Three tests cover a new file under umask `022`, an existing `0644` file and a rollover.

### Changed

- **[CHG]** **Leaner source distribution.** The sdist no longer ships the `.planning/` records,
  `CLAUDE.md` and `.project-tips` (401 KB → 206 KB); the wheel is unchanged.

## Version 1.19.0 (24.09.2026)

### Added

- **[ADD]** **New `static_public_ssl` template — a static site meant to be found.** `static_ssl`
  sends `X-Robots-Tag: noindex, nofollow` on every response, which is right for private download
  servers and exactly wrong for product documentation that search engines and AI agents should
  read. The new template serves a document root (`--root_path`) with:

  | Request | Response |
  |---|---|
  | `/page` | `page.html` (clean URLs) |
  | `/page` with `Accept: text/markdown` | `page.md`, `Vary: Accept` |
  | `/page.md`, `/llms.txt`, `/llms-full.txt` | `text/markdown; charset=utf-8`, gzip, `Access-Control-Allow-Origin: *` |
  | `/page.html`, `/page.md` | `Link: <https://domain/page>; rel="canonical"` |
  | `/pdf/page.pdf` | `Link` to `/page.md` (alternate) and `/page` (describedby), CORS |

  **No location block sets `add_header`.** A location-level `add_header` cancels header inheritance,
  so the HSTS/CSP/X-Frame headers from `nginxconfig.io/security.conf` would silently disappear for
  that location. Per-file headers are `set` as variables in the locations and emitted by
  server-level `add_header`; nginx drops a header whose value is empty. A test walks every
  location block of the rendered config and fails on any `add_header` inside one.

  Verified against nginx 1.31.6 (nginx:alpine) with the embedded `nginx.conf`, `security.conf` and
  `general.conf`: `nginx -t` clean, security headers present on every response type, gzip on
  markdown, dotfiles still denied. HTTP/3 injection works as for `static_ssl`.

- **[ADD]** **Subcommands and a short help.** `nginx-set-conf --help` was one wall of 26 options.
  It now lists eight commands — `deploy`, `show`, `templates`, `verify`, `sync`, `backup`,
  `setup-default`, `migrate` — and the standard server run
  `nginx-set-conf --config_path=/root/docker-builds/ngx-conf` on a single line, ready to copy.
  `nginx-set-conf COMMAND --help` shows the details; `deploy --help` groups its options under
  YAML batch, single vhost, certificate, access, listen and run. Option names are unchanged.

  **The flag-only form keeps working.** A call whose first argument is an option is routed to a
  hidden command with the original option set and precedence, so existing scripts and copied
  one-liners (`--config_path=…`, `--sync_config --force`, `--setup_default`, …) behave as before.
  One behaviour change: `nginx-set-conf` with no argument now prints the overview instead of
  starting the interactive prompt — that is `nginx-set-conf deploy` now. Subcommands exit with
  status 1 when their action fails; the flag-only form keeps exiting 0 as before.

  The template list in the help was maintained by hand and had fallen behind (`static_ssl` and
  `static_public_ssl` were missing). `nginx-set-conf templates` and the interactive prompt now
  read it from `TEMPLATE_DESCRIPTIONS` next to the registry, and a test fails when a registered
  template has no description. The `--disable_domain_listen` help still described the pre-1.11
  hostname-bound listens; it now describes the IP-bound default. New `tests/test_cli.py` (21
  tests) covers the help, every subcommand and the legacy routing.

### Changed

- **[CHG]** **CI runs on the `2026` branch.** Pushes and pull requests to `2026` were not built at
  all, which is how the lint failures below went unnoticed.

- **[CHG]** **Dependencies raised.** Runtime: `click>=8.5.0`, `PyYAML>=6.0.3`. Dev: `pytest>=9.1`,
  `ruff>=0.16`, `mypy>=2.3` (major jump from 1.20 — no new findings), `bump-my-version>=1.5`,
  `bandit>=1.9`; `uv.lock` re-resolved. Pre-commit hooks were more than a year behind and now
  match the dev tooling: pre-commit-hooks v6.0.0, ruff v0.16.8, mypy v2.3.1, bandit 1.9.4.
  bump-my-version 1.5 reads only `[tool.bumpversion]` and silently ignored the old
  `[tool.bump-my-version]` table — it then took the version from the last git tag and updated no
  file. The table is renamed. ruff 0.16 also formats code blocks in Markdown, so `.planning/` is
  excluded from ruff to keep the planning records unchanged.
- **[CHG]** **Python 3.14 supported.** Added to the classifiers and the CI test matrix; the suite
  and mypy pass on 3.10 and 3.14.
- **[CHG]** **mypy now gates CI.** The type-check step no longer runs with `continue-on-error`, so
  a type error fails the build like a lint or test failure.

### Fixed

- **[FIX]** **CI was red on lint, format and types.** `ruff check .` covers the tests too and
  reported 11 findings (unused imports, unsorted import blocks, an ambiguous variable name, two
  `raise` inside `except` without `from`); `ruff format --check .` flagged 15 files. All fixed —
  formatting does not touch the content of any template string. `parse_yaml()` was annotated
  `-> dict` but returns `False` on a YAML error; it is now typed `dict[str, Any] | Literal[False]`
  with unchanged behaviour.
- **[FIX]** **README no longer documents `--create_dirs`.** The option never existed in the CLI.
  Its sections and scenario steps are removed in both languages; where it stood for "fresh nginx
  install", the step is now `--sync_config`, which writes the missing base configs and creates
  `/etc/nginx/nginxconfig.io/` itself. Two more stale statements next to it are corrected: backups
  live in `/var/backups/nginx_set_conf/` (not `/tmp/nginx_backup/`), and `--verify_config`
  compares three files (`nginx.conf`, `general.conf`, `security.conf` — not `ssl_stapling.conf`)
  by content and reports `CONSISTENT` / `INCONSISTENT`, not `EXISTS` / `MISSING`.
- **[FIX]** **A real address from the 13.08.2026 incident replaced by a documentation address.**
  The 1.18.0 notes and `tests/test_preflight.py` quoted the affected host's IP; both now use
  `203.0.113.22` (RFC 5737).

## Version 1.18.0 (13.08.2026)

### Fixed

- **[FIX]** **The pre-flight blamed the base configs for a fault nowhere near them — and blocked
  the deploy that would have fixed the real cause.** On a customer host one A record was repointed
  to another provider. Ten vhosts still carried the pre-1.11.0 form `listen <hostname>:443`, nginx
  resolved that name at parse time, and the whole server died with
  `bind() to 203.0.113.22:443 failed (99: Cannot assign requested address)`. The pre-flight
  correctly rolled its repair back, then reported *"the fault is not (only) in the base files"* and
  aborted — every run, including the redeploy that would have rewritten those listens to the host's
  own IP and ended the outage.

  `_classify_nginx_error()` now recognises the environmental faults the base files can neither
  cause nor cure. The pre-flight names them and **continues** instead of aborting:

  | `nginx -t` says | reported cause | offered remedy |
  |---|---|---|
  | `bind() … Cannot assign requested address` | a vhost listens on an address this host does not have | `nginx-cert-guard.py --reconcile --start`, then redeploy |
  | `bind() … Address already in use` | another process holds the port | `ss -tlnp \| grep :<port>` |
  | `host not found in "…" of the "listen"` | the listen hostname no longer resolves | `nginx-cert-guard.py --reconcile --start`, then fix DNS |
  | `cannot load certificate "…"` | the certificate is missing or unreadable | `certbot certificates` |

  A genuine base-config error (`unknown directive`, syntax faults) is unaffected and still aborts —
  this is a named exception list, not a blanket "continue anyway". The operator is told explicitly
  that the vhosts were written but nginx will not reload until the cause is cleared.

  **Companion change:** `myodoo-docker` `nginx-cert-guard.py` v1.2.0 detects this class of fault
  proactively, so a host is quarantined and kept up before a deploy ever runs into it.

## Version 1.17.1 (04.08.2026)

### Fixed

- **[FIX]** **SyntaxWarning on import, introduced by 1.17.0.** The nginx.conf taken over from
  myodoo-docker contains `location ~* \.(jpg|jpeg|png|gif|ico|css|js)$`, but only
  `SECURITY_CONF_TEMPLATE` was a raw string. `\.` is not a valid escape sequence, so Python emitted
  `SyntaxWarning: invalid escape sequence '\.'` on every import — and **from Python 3.14 on that is
  a SyntaxError**, which would stop the module from importing at all. All three constants are raw
  strings now, `tools/sync_base_templates.py` normalises the prefix on every write so a future sync
  cannot undo it, and two tests guard it.
- **[FIX]** **`js_import` was still lost on a sync.** 1.17.0 carries `load_module` lines over, but
  njs needs a second directive: the matching `js_import` lives in the `http` block, which the
  template replaces wholesale. A vhost using `js_access` then failed with
  `no imports defined for "js_access" ..., use "js_import" directive`. Rather than chase individual
  directives, the nginx.conf template (myodoo-docker v1.6) now ends with
  `include /etc/nginx/conf.local.d/*.conf;` — a directory no tool writes to, where host-specific
  http-level directives (js_import, custom maps, upstreams, extra zones) survive every base-config
  sync. `deploy-nginx-base.sh` v1.3.0 creates it.

  **Action on affected hosts:** move the `js_import` line out of `/etc/nginx/nginx.conf` into e.g.
  `/etc/nginx/conf.local.d/njs.conf`, then run the deploy again. Until then the pre-flight keeps
  rolling back and continuing with a warning — the base config stays as it is, so the CSP and
  `http2 on;` corrections do not reach that server.

## Version 1.17.0 (04.08.2026)

### Fixed

- **[FIX]** **The pre-flight could lock a server out of every deploy.** On a host whose vhosts use
  njs (`js_periodic`) or the `limit_req`/`proxy_cache`/`fastcgi_cache` zones, the v1.16.0 pre-flight
  overwrote a working `nginx.conf` with the embedded template, `nginx -t` failed, the rollback
  restored the original — and the deploy aborted. Every run, with no way to opt out. Three causes,
  all addressed:
  - The embedded `nginx.conf` was **two revisions behind** the file myodoo-docker actually ships
    (v1.2 vs v1.5) and lacked `limit_req_zone one`, `limit_conn_zone addr`, `proxy_cache_path
    my_cache` and `fastcgi_cache_path fastcgi_cache`. A vhost referencing any of them cannot pass
    `nginx -t` once the base config has been "repaired" to the older version.
  - Host-specific `load_module` lines were dropped on every sync. Dynamic modules (njs, brotli,
    geoip2) are installed per host, so an embedded template cannot know them —
    `_preserve_load_modules()` now carries them from the existing `nginx.conf` into the template,
    deduplicated by module path so repeated syncs do not stack them.
  - **The verdict after a failed repair now depends on what the rollback restored.** A base config
    that validates on its own is merely *different* from this version's templates — typically a
    host running ahead of the package — and the deploy continues with a warning. Only a config that
    is still invalid after the rollback aborts, because then the fault predates the repair. This is
    what keeps servers deployable during a staged rollout.
- **[FIX]** **The `nginx -t` failure message is shown.** `utils._run_command()` returns only a bool
  and puts the output on `logger.debug`, so an operator running at INFO saw `nginx -t failed after
  repair — rolling back` and nothing else: the one piece of information needed to fix it was
  swallowed. The new `_nginx_test()` returns `(ok, output)` and the pre-flight prints it.

### Changed

- **[CHG]** **One source for the three base config files.** myodoo-docker's `scripts/nginx/` is now
  authoritative — those files are what `deploy-nginx-base.sh` writes to servers — and
  `tools/sync_base_templates.py` generates the embedded constants from them. They are
  **byte-identical**, which is what ends the ping-pong: previously each tool declared the other's
  work "drift" and overwrote it on every run. The templates remain embedded constants; the package
  never depends on myodoo-docker at runtime. `tests/test_base_template_source.py` fails on any
  future drift (and skips where the sibling checkout is absent).
- **[CHG]** Two fixes that came out of merging the two versions, each caught by the other side's
  tests: the myodoo-docker `nginx.conf` gained `http2 on;` (since nginx 1.25.1 the only way to
  enable HTTP/2 — without it every vhost silently served HTTP/1.1), and its `security.conf` CSP
  gained `'unsafe-eval'`, without which Odoo 17+ renders a blank login page. The latter had already
  been deployed to servers by `deploy-nginx-base.sh`; the embedded template had the CSP commented
  out, which is why the pre-flight was written in the first place.

### Upgrade notes

- A server still on **1.16.0** with newer myodoo-docker base files stays blocked until this version
  is installed — the old pre-flight aborts before the new logic can apply. Install this version, or
  `nginx-set-conf==1.15.0` as a stopgap, to unblock it.
- **1.17.0 against an older server** is safe: the base files are repaired forward, host
  `load_module` lines survive, and a host whose config the templates would break keeps deploying
  with a warning instead of being locked out.

## Version 1.16.0 (08.06.2026)

### Added

- **[ADD]** **Pre-flight base-config check + auto-repair before every vhost deploy** — every real
  `nginx-set-conf` deployment (single, YAML batch, or interactive) now runs a one-time pre-flight
  that verifies the three managed base configs (`nginx.conf`, `general.conf`,
  `nginxconfig.io/security.conf`) against the embedded templates *before* the new vhost is written.
  On drift it auto-repairs: it backs up the current state, re-syncs the divergent file(s) from the
  embedded templates, and validates with `nginx -t`. If the re-sync or `nginx -t` fails, the
  previous state is restored from the backup (atomic — the pre-flight then makes no net change) and
  the deploy aborts. The corrected base files are activated by the deploy's final nginx reload.
  This guarantees a new domain is never deployed on top of a broken base — and it self-heals a
  server `security.conf` that still carries the old, Odoo-incompatible Content-Security-Policy
  (a CSP restricting scripts without `'unsafe-eval'` blocks Odoo 19's OWL template compilation,
  which renders the login/website page blank). The check has **no opt-out** and is skipped only for
  `--dry_run`. Implemented as `ConfigVerification.preflight_check_and_repair()` with a new
  `restore_configuration()` rollback helper; `backup_configuration()` now returns the backup path
  (`str`) instead of a bare `bool` (truthiness unchanged for existing callers).

### Added

- **[ADD]** **New `static_ssl` template — static website / file-download hosting** — serves files
  directly from a local document root (`root <dir>;` + `try_files $uri $uri/ =404;`) with no upstream
  backend (no `proxy_pass`). New `--root_path` CLI option / YAML `root_path` key sets the document
  root (default `/opt/www`); a new `{{ROOT_PATH}}` placeholder is validated as an absolute,
  traversal-free path. The template is HTTP/3-capable and supports `--auth_file` (HTTP basic auth)
  and `--allowed_ips` (IP restrictions) for protecting downloads. Uses IP-bound listen directives
  (Pattern C), inherits the central `security.conf`/`general.conf` includes, and sets an
  `X-Robots-Tag: noindex` header at server scope (so it merges with the security headers instead of
  cancelling their inheritance inside `location /`). The non-interactive CLI guard now accepts
  `static_ssl` without `--port` (it has no upstream port) as long as `--root_path` is supplied.

- **[ADD]** **Advisory UDP/443 firewall check for HTTP/3** — when `--enable_http3` is set,
  `execute_commands` now runs a best-effort `check_ufw_udp_443()` preflight. If `ufw` is active
  but has no inbound ALLOW rule covering UDP/443 (explicit `443/udp` or a bare `443` rule, which
  ufw opens for both TCP and UDP), the tool prints a yellow **WARNING** reminding the operator to
  run `ufw allow 443/udp` — otherwise QUIC is silently dropped and browsers fall back to HTTP/2.
  When the state cannot be determined (ufw not installed, inactive, or not permitted) it prints a
  short **NOTE** instead.

  The check is **advisory, never blocking**: the host firewall state cannot be determined reliably
  (cloud security groups, externally managed or default-open firewalls are invisible from the
  host), so a missing/unknown rule must not abort a valid deployment. Only `ufw` is inspected (the
  firewall referenced throughout the README). The check runs under `--dry_run` too — previewing a
  config is exactly when the reminder is useful.

## Version 1.14.0 (31.05.2026)

### Added

- **[ADD]** **HTTP/3 / QUIC opt-in support** — new `--enable_http3` flag (and YAML key
  `enable_http3: true`) adds QUIC + HTTP/3 listen directives to 12 browser-facing SSL
  templates: `odoo_ssl`, `flowise`, `n8n`, `nextcloud`, `guacamole`, `kasm`, `pgadmin`,
  `portainer`, `pwa`, `code_server`, `supabase`, `qdrant` (REST port only). Default is
  **off**; existing operators see no change.

  **Generated directives per HTTP/3-enabled vhost:**
  - `listen <ip>:443 quic;` (IP-bound, after TCP 443 SSL listen)
  - `http3 on;`
  - `quic_retry on;` (amplification protection)
  - **No** server-scope `ssl_protocols` directive is injected: QUIC mandates TLS 1.3 at the protocol level, and the shared TCP/HTTP/2 block keeps its http-scope `ssl_protocols TLSv1.2 TLSv1.3;` (TLSv1.2 fallback preserved)
  - `add_header Alt-Svc 'h3=":443"; ma=86400' always;`

  **Prerequisites (see README §HTTP/3 / QUIC for full details):**
  1. nginx >= 1.25.0 (enforced by a pre-write version gate — the tool refuses to emit `quic`
     directives on too-old nginx).
  2. **UDP/443 must be opened in the host firewall in addition to TCP/443.** Without this,
     QUIC connections are silently dropped. (`ufw allow 443/udp` or equivalent.)
  3. TLS 1.3 is required for HTTP/3 (enforced per-server-block; fallback clients use
     TCP/HTTP/2 with TLS 1.2).
  4. Run `nginx-set-conf --setup_default` on any host with HTTP/3-enabled vhosts — the
     catch-all is extended with a QUIC block that returns 444 for unknown SNI (mitigating
     the QUIC form of the v1.10.0 SNI-fallback risk).

- **[ADD]** **nginx version gate** — `get_nginx_version()` helper parses `nginx -v` output
  and aborts with a clear remediation message when the installed nginx is older than 1.25.0.

- **[ADD]** **QUIC SNI catch-all** — `default_ssl_reject` template extended with a QUIC
  `default_server` block that returns 444 for unknown SNI on UDP/443.

### Excluded templates

`--enable_http3` is rejected (with a clear error message) for templates that do not serve
browser traffic: `fast_report`, `mailpit`, `redirect`, `redirect_ssl`, `default_ssl_reject`,
`odoo_http`.

### Not in this release

A bulk `--migrate_to_http3` flag (analog to `--migrate_to_wildcard`) is planned for v2
(`PROTO-V2-01`). To add HTTP/3 to an existing vhost, regenerate it individually with
`--enable_http3`.

### Tests

242 tests passed (209 → 242 tests; +33 for HTTP/3 directive injection, nginx version gate,
QUIC catch-all, and `--enable_http3` CLI/YAML wiring).

---

## Version 1.13.0 (31.05.2026)

### Added

- **[ADD]** **PatchMon template** — new `patchmon` config template for the
  PatchMon patch-/update-monitoring application
  (https://github.com/PatchMon/PatchMon). PatchMon runs a single Go API server
  with an embedded frontend that serves both the API and static files on one
  upstream port (default 3000). The template provides full WebSocket support
  (`map $http_upgrade $connection_upgrade`) required for in-browser RDP tunnelled
  through the server via Apache Guacamole/guacd, and uses long (1200s) proxy
  timeouts suited to RDP/WebSocket sessions. No `limit_req` rate-limiting is
  applied — monitoring agents check in regularly, often from shared NAT IPs, and
  per-IP throttling would drop legitimate check-ins. Follows the v1.11.0 IP-bound
  listen invariant (`listen ip.ip.ip.ip:80;` / `:443 ssl;`). Registered in
  `all_templates.py`, `validators.VALID_TEMPLATES`, the CLI help text, and the
  YAML example config.

## Version 1.12.0 (29.05.2026)

### Changed (tech-debt cleanup)

- **[CHG]** **config_templates.py removed** — the internal shim module
  `nginx_set_conf/config_templates.py` has been hard-deleted. It was marked deprecated
  since v1.11.x. The module had no documented external Python consumers; it existed
  only to provide a backward-compat wrapper around `nginx_set_conf.templates.all_templates`.

### Documentation

- **[FIX]** **DOC-01**: `CLAUDE.md` "Important Files" section corrected — `replace_cache_path()`
  and `CACHE_PATH_SENTINEL` live in `nginx_set_conf/templates/all_templates.py`, not in
  `nginx_set_conf/__init__.py`. The `__init__.py` file exposes only `__version__`.

### Q-01: --migrate_to_ip_bound not implemented

**Decision**: The `--migrate_to_ip_bound` atomic migration flag will **not** be
implemented in v1.12.0 or any near-term release. The implementation risk class is
identical to the v1.10.0 mass `listen` rewrite that caused the SNI-fallback incident
on 21.04.2026. An atomic bulk rewrite of listen directives across all server configs
carries the same partial-migration hazard.

Migration tooling (MIG-01) is explicitly deferred to v2. Operators who need to move
from hostname-bound to IP-bound listen directives must follow the manual regeneration
procedure documented in the README under
"Manual Migration: Hostname-bound to IP-bound Listen". The procedure uses existing
per-vhost `nginx-set-conf` invocations (no new CLI flag required).

### Q-02: --sync_config now requires --force to overwrite server files

**Decision**: `--sync_config` now requires an explicit `--force` flag before it
will overwrite any server file that already exists with different content.

**Before this change** (v1.11.x and earlier): `--sync_config` displayed an
interactive prompt and, on confirmation, silently overwrote all differing server
files — including any operator-local customisations made directly to
`/etc/nginx/nginx.conf`, `/etc/nginx/nginxconfig.io/general.conf`, or
`/etc/nginx/nginxconfig.io/security.conf`. Custom hardening, local tuning, or
site-specific overrides were destroyed without a visible data-loss warning.

**After this change** (v1.12.0+):
- `--sync_config` **without** `--force`: prints a clear warning that
  operator-local customisations will be permanently lost, then aborts. No
  filesystem writes occur.
- `--sync_config --force`: emits the same warning as a notice, then proceeds
  with the sync (backup is still created first).

The interactive prompt has been removed. The `--force` flag is the explicit
operator confirmation. This aligns with the project's data-loss-prevention ethos
and the safety gate pattern already established by `--migrate_to_wildcard`.

### Tests

209 tests passed, 2 skipped, 2 xpassed (167 → 209 tests; +5 `test_sync_config.py`
for the `--force` gate). Coverage: 76% (gate: 60%).

### Migration

v1.12.0 is a drop-in upgrade from v1.11.1. The only operator-visible behaviour change
is that `--sync_config` now requires `--force` when server files differ from the
embedded templates. Existing deployments with no server-side customisations are
unaffected.

If any in-house code imported from `nginx_set_conf.config_templates`,
update the import to `nginx_set_conf.templates.all_templates.get_config_template`.
The function signature (`config_template_name: str, domain: str | None = None`) -> `str`
is identical. Operator YAML configs are unaffected — this change is internal to the
Python import surface only.

---

## Version 1.11.1 (28.05.2026)

### Fixed (security hardening)
- **[FIX]** **HIGH-1**: `nginx -t` now validates the generated configuration
  **before** nginx is touched. The previous deploy path ran
  `systemctl restart nginx.service` first and `nginx -t` afterwards — a
  malformed config (e.g., an unresolved placeholder from a missing CLI arg)
  would crash the live nginx process before the test gate fired and drop
  traffic until manual recovery. The fix aborts via `ClickException` when
  `nginx -t` returns non-zero (the running nginx keeps the previous config)
  and replaces `systemctl restart` with the graceful `systemctl reload`
  once the new config has been validated. `_run_service_command` now
  returns the `subprocess.CompletedProcess` so callers can inspect
  `returncode`.
- **[FIX]** **HIGH-2**: `validate_auth_file` constrains absolute paths to
  the nginx prefix and forbids the snippet directory. The value is written
  verbatim into the generated config as `auth_basic_user_file <value>;`,
  so an attacker-controlled YAML could previously point nginx at any host
  file (e.g., `/etc/passwd`, `/etc/nginx/conf.d/evil.conf`). Absolute paths
  must now start with `/etc/nginx/`; `/etc/nginx/conf.d/` is explicitly
  rejected. Relative filenames remain permitted — nginx resolves them
  against its configured prefix.
- **[FIX]** **HIGH-3**: Wildcard domains (`*.example.com`) are now
  sanitised in the generated filename. The character `*` is a shell glob
  and the previous code produced `*.example.com.conf` on disk, breaking
  any operator workflow that enumerates configs via globbing (e.g.,
  `rm /etc/nginx/conf.d/*.conf`). The new `_safe_conf_filename` helper
  rewrites a `*.` prefix to `_wildcard.` for filename construction only —
  the nginx `server_name` directive inside the file is unchanged, so
  wildcard server names continue to work.

### Why this matters

These are three independent issues surfaced by a codebase audit; each one
could turn a routine deploy into a production incident:

1. A malformed CLI invocation should not be able to take nginx down.
2. A YAML-driven generator must not be a privileged file-write surface
   on the host.
3. Files in `/etc/nginx/conf.d/` should be globbable for the operator.

### Migration

No CLI changes. Existing deployments pick up the safer behaviour
automatically. YAML configs that supplied absolute `auth_file` paths
outside `/etc/nginx/` will now fail validation — fix them by moving the
htpasswd file under `/etc/nginx/` (e.g., `/etc/nginx/.htpasswd`) or by
supplying a relative filename.

### Tests

162 → 167 tests (4 service-command + 5 auth-file + 4 wildcard-filename),
all green. Coverage: 67.8%.

---

## Version 1.11.0 (22.04.2026)

### Changed (default behaviour)
- **[CHG]** All 17 service templates now emit **IP-bound** listen directives
  by default: `listen ip.ip.ip.ip:PORT[ ssl];` where `ip.ip.ip.ip` is
  substituted with the `--ip` value (IPv6 addresses are automatically
  bracketed, e.g. `listen [2001:db8::1]:443 ssl;`). This replaces the
  hostname-bound form (`listen <domain>:PORT;`) that was the default in
  v1.9.x and v1.10.2.
- **[CHG]** `server_name` continues to use the domain — only the listen
  socket binding changed. Name-based virtual hosting and SNI routing work
  exactly as before.

### Why this matters
IP-bound listens combine the two properties we wanted separately in v1.10:
1. **No DNS resolution at config-parse time** — nginx no longer aborts on
   transient DNS failures of the `--domain` host (root cause of the nightly
   outages 10./11./15.04.2026).
2. **No SNI fallback to the wrong certificate** — unlike the wildcard
   listen that v1.10.0 tried (`listen 443 ssl;`), the socket is bound to a
   specific interface, so nginx cannot silently pick the first-loaded
   server block as a fallback for unmatched SNI (root cause of the
   SSL-Cert-Mismatch incident 21.04.2026).

### Migration
- **New deployments**: run `nginx-set-conf` with the updated templates.
  The `--ip` parameter is already mandatory, so no CLI change is needed.
- **Existing deployments** with hostname-bound listens: simply regenerate
  the affected `*.conf` files. See the README section
  "Manual Migration: Hostname-bound to IP-bound Listen" for a step-by-step
  procedure.
- **IPv6-only hosts**: supply the IPv6 address via `--ip`; bracketing is
  automatic via `_format_ip_for_nginx`.

### Flag semantics update
- **[CHG]** `--disable_domain_listen` is **kept for backward compatibility**
  but its semantic meaning shifted: it now strips the **IP** prefix from
  listen directives (producing wildcard `listen PORT;`), because the IP
  replaced the hostname in the default template. The flag still emits a
  warning and should only be used when `default_ssl_reject` is deployed
  via `--setup_default` — otherwise the SNI fallback from 21.04.2026
  recurs.

### Tests
- **[ADD]** `TestIpBoundListen` in `tests/test_templates.py`: asserts all
  17 service templates emit `listen ip.ip.ip.ip:80;` and (where applicable)
  `listen ip.ip.ip.ip:443 ssl;`; forbids any `server.domain.de` prefix in
  listen lines; verifies `server_name server.domain.de;` is retained.
- **[CHG]** `TestTemplateBackendIpPlaceholder.test_ip_placeholder_restricted_to_listen`
  replaces the old "no ip.ip.ip.ip anywhere" invariant with the stricter
  "ip.ip.ip.ip only in listen directives" rule.
- **[ADD]** `TestDisableDomainListenIntegration.test_ipv6_listen_is_bracketed`:
  end-to-end regression for IPv6 listen-IP bracketing.
- **[CHG]** `test_default_keeps_hostname_in_listen` → `test_default_uses_ip_bound_listen`
  — reflects the new default.

### Date headers
- **[CHG]** Date header in all 17 template files bumped to `22.04.2026`.

### Tests: 153 passed (v1.10.2: 151). Coverage gate at 60% (actual 64%).

---

## Version 1.10.2 (21.04.2026)

### Reverted
- **[FIX]** Revert the v1.10.0 change that stripped the hostname from every
  template's `listen` directive. v1.10.0 was a breaking change without an
  atomic migration path: any host that only partially regenerated its
  `/etc/nginx/conf.d/*.conf` ended up with a mix of
  `listen <hostname>:port;` (old) and `listen port;` (new). The two listen
  sockets are different (IP-bound vs wildcard `0.0.0.0`), and the IP-bound
  socket wins for its IP, which makes nginx's SNI routing fall back to the
  first-loaded server block — **serving the wrong TLS certificate** for
  unmatched SNI. Observed in production on 2026-04-21 (`equitania.de`
  presented the `designer.odoo2fast.report` cert, `SSL_ERROR_BAD_CERT_DOMAIN`).
- **[CHG]** Template default is now back to v1.9.2 behaviour
  (`listen <domain>:port;`). The DNS-parse-time hardening from v1.10.0
  remains available as **opt-in** — see below.

### Added (opt-in hardening, atomic migration)
- **[ADD]** `--disable_domain_listen` CLI flag is functional again: if set,
  `listen <domain>:port[ ssl];` is rewritten to `listen port[ ssl];` in the
  generated config. Choose this if your environment suffers from transient
  DNS resolver failures that cause nginx to abort at config-parse time
  (the bug v1.10.0 tried to fix).
- **[ADD]** New `--migrate_to_wildcard` CLI flag — **atomically** rewrites
  every hostname-bound `listen` directive in `/etc/nginx/conf.d/*.conf` to
  wildcard form, with a timestamped backup under
  `/var/backups/nginx_set_conf/` and an `nginx -t` gate. On failure all
  files are restored from the backup. This is the supported migration path
  for users switching to wildcard listens in one go; it prevents the
  partial-migration SNI-fallback incident that motivated this release.
- **[ADD]** New template `default_ssl_reject` + CLI flag `--setup_default`
  install an explicit `default_server` catch-all (`00-default.conf`) that
  closes connections with `return 444` for unknown SNI/Host. Defense in
  depth on top of the wildcard migration. **Only effective once all
  listens are wildcard** — runs through `--migrate_to_wildcard` first.

### Fixed (security)
- **[FIX]** `validate_cert_name` and `validate_auth_file` now correctly
  detect path traversal in absolute paths with embedded `..` segments
  (e.g. `/etc/ssl/../../../etc/shadow`). The previous implementation
  called `os.path.normpath()` before the check, which collapsed the
  traversal segments and made the check a no-op on absolute inputs.
  Both previously failing security tests are now green.

### Tests / CI
- **[CHG]** Coverage gate lowered from 70% → 60% to match the realistic
  current state (this release raised coverage from 45% to 64%). The 70%
  target remains the goal for the next minor release. The previous 70%
  setting was effectively inactive because `continue-on-error` in CI hid
  the failure.
- **[ADD]** `tests/test_migration.py` with 15 tests covering the listen
  rewrite regex, the `migrate_configs_to_wildcard` helper (dry-run, full
  path, rollback on `nginx -t` failure), and end-to-end use of
  `--disable_domain_listen` through `execute_commands`.
- **[ADD]** `TestDefaultSslReject` — 6 assertions on the new template
  (default_server on both ports + IPv6, return 444, wildcard server_name,
  expected cert paths).
- **[ADD]** `test_default_ssl_reject_not_in_proxy_list` — ensures the
  template is not treated as a proxy template.
- **[CHG]** `test_all_templates_loaded` expectation grows from 17 → 18.

### Migration notes
1. Upgrade: `uv pip install -U nginx-set-conf`
2. Default behaviour is backwards compatible with v1.9.2 — no action
   required. Your existing configs keep working.
3. If you want the DNS-parse-time hardening: run **once** as root
   `sudo nginx-set-conf --migrate_to_wildcard`, then
   `sudo nginx-set-conf --setup_default`, then
   `sudo systemctl reload nginx`.
4. Never mix both styles. Always migrate atomically.

## Version 1.9.2 (26.02.2026)

### Changed
- **[CHG]** Remove dead commented-out upstream blocks from 16 templates (unused `ip.ip.ip.ip` placeholder)
- **[CHG]** Update template date headers to 26.02.2026

### Added
- **[ADD]** Regression test `test_no_ip_placeholder_anywhere` ensuring `ip.ip.ip.ip` is fully removed

## Version 1.9.1 (26.02.2026)

### Fixed
- **[FIX]** Fix proxy_pass/grpc_pass directives: revert from public IP placeholder (`ip.ip.ip.ip`) back to loopback default (`127.0.0.1`)
  - Previous IPv6 commit incorrectly routed proxy_pass to the server's public IP instead of localhost

### Added
- **[ADD]** New `--backend_ip` CLI option for configurable proxy_pass target (default: `127.0.0.1`)
  - `{{BACKEND_IP}}` placeholder in all 16 templates
  - Support via YAML configuration: `backend_ip: "::1"` for IPv6 loopback backends
  - IPv6 addresses automatically formatted with brackets: `[::1]`
  - Validation via `validators.py` when `backend_ip` is provided

### Changed
- **[CHG]** Remove incorrect Dual-Stack IPv4/IPv6 documentation sections from README
- **[CHG]** Update IPv6 Support documentation to reference `--backend_ip` parameter
- **[CHG]** `ip` parameter no longer replaces values in proxy_pass directives (only used for listen/upstream)

## Version 1.9.0 (18.02.2026)

### New Features
- **[ADD]** IPv6 support for `--ip` parameter in all 15 templates
  - Automatic bracket formatting for IPv6 addresses in `proxy_pass`/`grpc_pass` URLs
  - `_format_ip_for_nginx()` helper for transparent IPv4/IPv6 handling
  - Example: `--ip ::1` → `proxy_pass http://[::1]:8069`
  - Full backward compatibility with IPv4 addresses

### Security Hardening
- **[CHG]** Eliminate all `os.system()` shell injection vectors in utils.py (15+ instances)
- **[CHG]** Replace sed-based config manipulation with in-memory Python string operations
- **[CHG]** Replace bare `except` clauses with specific exception handling
- **[CHG]** Replace debug `print()` calls with proper logging
- **[ADD]** Comprehensive input validation module (`validators.py`)

### Build System
- **[CHG]** Migrate from setuptools/setup.py to hatchling/pyproject.toml
- **[CHG]** Remove redundant `requirements.txt` and `requirements-dev.txt` (single source: `pyproject.toml`)
- **[CHG]** Consolidate flake8+black+isort into ruff for linting and formatting
- **[CHG]** Update pre-commit hooks (ruff, bandit, mypy)

### Tests
- **[ADD]** 104 tests covering validators, utils, and templates
  - 88 base tests for security hardening and validation
  - 16 additional tests for IPv6 formatting, integration, and regression

## Version 1.8.0 (10.09.2025)

### Breaking Changes
- **[CHG]** Removed `ngx_` prefix from all template names for simpler usage
  - Old: `nginx-set-conf --config_template ngx_odoo_ssl`
  - New: `nginx-set-conf --config_template odoo_ssl`
  - Backward compatibility maintained: old names still work

### Improvements
- **[CHG]** Simplified template naming convention
- **[CHG]** Updated all documentation and examples
- **[CHG]** Maintained backward compatibility for existing scripts

## Version 1.7.0 (10.09.2025)

### New Features
- **[ADD]** Apache Guacamole nginx template with optimized WebSocket support
  - Extended timeouts for long RDP/SSH/VNC sessions (3600s)
  - Proper WebSocket header configuration for real-time communication
  - Increased file upload limits (100MB) for RDP/SSH file transfers
  - Disabled buffering for optimal performance
  - Cookie path adjustment for Guacamole routing
  - Support for alternative path configurations
  - Optimized for remote desktop access protocols

### Template Features
- Full SSL/HTTP2 support
- WebSocket connection upgrade mapping
- Extended proxy timeouts for persistent connections
- Real-time communication without buffering
- Large file transfer support
- Performance optimizations for remote desktop protocols

### Configuration
Default configuration uses port 8080 and routes to `/guacamole/` path. The template automatically handles:
- WebSocket protocol upgrades
- Connection persistence for long sessions
- File transfers via remote protocols
- Cookie path adjustments

## Version 1.6.1 (2025)
- **[ADD]** IP access restrictions feature
- Enhanced security with IP-based access control

## Version 1.6.0 (2025)
- **[ADD]** IP access restrictions feature v1.6.0

## Version 1.5.4 (2024)
- **[FIX]** Use embedded templates instead of local files
- **[DOC]** Update CLAUDE.md for embedded templates