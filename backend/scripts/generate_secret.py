"""Generate a production-grade SECRET_KEY."""
import secrets
print(secrets.token_urlsafe(48))
