"""
Template for Stalwart mail server NGINX configuration with SSL/HTTP2 support.
"""

TEMPLATE = """# Template for Stalwart mail server (WebUI, JMAP, CalDAV/CardDAV) NGINX configuration with SSL/HTTP2 support
# 28.11.2026

map $http_upgrade $connection_upgrade {
  default upgrade;
  '' close;
}

proxy_cache_path /tmp levels=1:2 keys_zone=my_cache:10m max_size=1g inactive=60m use_temp_path=off;
limit_req_zone $binary_remote_addr$http_x_forwarded_for zone=iprl:16m rate=500r/m;

server {
    listen ip.ip.ip.ip:80;
    server_name server.domain.de;
    rewrite ^/.*$ https://$host$request_uri? permanent;
}

server {
    listen ip.ip.ip.ip:443 ssl;
    server_name server.domain.de;

    # HTTP/2 is enabled globally in nginx.conf
    # Security headers including HSTS are in nginxconfig.io/security.conf

    access_log /var/log/nginx/server.domain.de-access.log combined buffer=512k flush=1m;
    error_log /var/log/nginx/server.domain.de-error.log warn;

    # ssl certificate files
    ssl_certificate /etc/letsencrypt/live/zertifikat.crt/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/zertifikat.key/privkey.pem;

    # SSL settings are defined globally in /etc/nginx/nginx.conf
    keepalive_timeout    60;

    # Stalwart enforces its own size limits (attachments, JMAP uploads)
    client_max_body_size 0;

    #ip_restrictions

    # security
    include                 nginxconfig.io/security.conf;

    # additional config
    include                 nginxconfig.io/general.conf;

    # JMAP push (SSE/WebSocket) keeps connections open for a long time
    proxy_connect_timeout 60s;
    proxy_send_timeout 3600s;
    proxy_read_timeout 3600s;

    location / {
        limit_req zone=iprl burst=500 nodelay;
        limit_req_log_level warn;
        proxy_http_version 1.1;
        proxy_pass http://{{BACKEND_IP}}:{{PORT}};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        # Exactly one trusted entry: Stalwart reads the client address from this
        # header (clientIpSource = xForwardedFor, forwardedHops = 1). Appending to a
        # client-supplied header would let clients forge their address.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        # No buffering: streaming responses and large uploads go straight through
        proxy_buffering off;
        proxy_request_buffering off;
    }
}
"""
