"""API-key check for every route except health.

Even though the API only listens on 127.0.0.1, any program on this laptop (or a malicious
web page making requests to localhost) could otherwise start runs or approve drafts.
"""

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.config import Settings
from app.dependencies import get_app_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(
    api_key: Annotated[str | None, Security(api_key_header)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> None:
    """Reject the request unless X-API-Key matches.

    `compare_digest` takes the same time whether the first or last character is wrong,
    so the key can't be guessed one character at a time by timing responses.
    """
    expected = settings.jobscout_api_key.get_secret_value().encode()
    if api_key is None or not secrets.compare_digest(api_key.encode(), expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key",
            headers={"WWW-Authenticate": "APIKey"},
        )
