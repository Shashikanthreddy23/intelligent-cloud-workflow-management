import subprocess
from typing import List, Dict, Any
from config import NGINX_CONF_PATH, COMPOSE_FILE

def generate_nginx_config(containers_weighted: List[Dict[str, Any]]) -> str:
    """
    Generates Nginx configuration with weighted upstream servers.
    """
    server_lines = []
    for c in containers_weighted:
        ip = c.get("ip", "127.0.0.1")
        weight = c.get("nginx_weight", 10)
        # Upstream target inside Docker network or localhost mapping
        target = f"{ip}:5000" if ip != "127.0.0.1" else "app:5000"
        resolve = " resolve" if target == "app:5000" else ""
        server_lines.append(f"        server {target}{resolve} weight={weight};")

    if not server_lines:
        server_lines.append("        server app:5000 resolve weight=10;")

    servers_str = "\n".join(server_lines)

    config = f"""events {{}}

http {{
    resolver 127.0.0.11 valid=5s ipv6=off;

    upstream flask_backend {{
        zone flask_backend 64k;
{servers_str}
    }}

    server {{
        listen 80;

        location / {{
            proxy_pass http://flask_backend;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header Connection "";
        }}
    }}
}}
"""
    return config

def update_and_reload_nginx(containers_weighted: List[Dict[str, Any]]) -> bool:
    """
    Writes new weighted configuration to nginx.conf, tests config, and reloads Nginx gracefully.
    """
    config_text = generate_nginx_config(containers_weighted)
    NGINX_CONF_PATH.parent.mkdir(parents=True, exist_ok=True)
    previous_config = NGINX_CONF_PATH.read_text(encoding="utf-8") if NGINX_CONF_PATH.exists() else None
    NGINX_CONF_PATH.write_text(config_text, encoding="utf-8")

    try:
        # Validate config inside Nginx container if running
        test_res = subprocess.run(
            ["docker", "compose", "-f", str(COMPOSE_FILE), "exec", "-T", "nginx", "nginx", "-t"],
            capture_output=True, text=True, check=False
        )

        if test_res.returncode != 0:
            if previous_config is not None:
                NGINX_CONF_PATH.write_text(previous_config, encoding="utf-8")
            print(f"[Load Balancer] Nginx rejected updated config: {test_res.stderr.strip()}")
            return False

        reload_res = subprocess.run(
            ["docker", "compose", "-f", str(COMPOSE_FILE), "exec", "-T", "nginx", "nginx", "-s", "reload"],
            capture_output=True, text=True, check=False
        )
        if reload_res.returncode != 0:
            print(f"[Load Balancer] Nginx reload failed: {reload_res.stderr.strip()}")
            return False
        return True
    except Exception as exc:
        if previous_config is not None:
            NGINX_CONF_PATH.write_text(previous_config, encoding="utf-8")
        print(f"[Load Balancer] Could not update Nginx: {exc}")
        return False
