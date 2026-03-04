"""Dev ngrok tunnel — exposes local webhook server to the internet."""

import structlog
from pyngrok import conf as ngrok_conf
from pyngrok import ngrok

logger = structlog.get_logger(__name__)


def start_tunnel(*, port: int, auth_token: str, domain: str | None = None) -> str:
    """Start ngrok tunnel. Returns public URL."""
    ngrok_conf.get_default().auth_token = auth_token
    tunnel = ngrok.connect(addr=port, domain=domain)
    public_url: str = tunnel.public_url
    logger.info("ngrok_tunnel_started", public_url=public_url)
    logger.info("unitalk_webhook_url", url=f"{public_url}/webhook/unitalk")
    return public_url


def stop_tunnel() -> None:
    """Stop all ngrok tunnels."""
    ngrok.kill()
    logger.info("ngrok_tunnel_stopped")
