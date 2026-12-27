
import logging

import jwt
from jwt import PyJWKClient, PyJWTError

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# Microsoft Entra ID configuration
TENANT_ID = settings.entra_tenant_id

ISSUER = (
    f"https://login.microsoftonline.com/"
    f"{TENANT_ID}/v2.0"
)

JWKS_URL = (
    f"https://login.microsoftonline.com/"
    f"{TENANT_ID}/discovery/v2.0/keys"
)

# Retrieves Microsoft's public signing keys.
jwks_client = PyJWKClient(JWKS_URL)

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
) -> dict:

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication scheme.",
        )

    token = credentials.credentials

    try:
        # Find the public key corresponding to the token's key ID.
        signing_key = jwks_client.get_signing_key_from_jwt(token)

        # Validate signature, issuer, audience and expiration.
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.entra_api_audience,
            issuer=ISSUER,
            options={
                "require": ["exp", "iat", "iss", "aud"],
            },
        )

        # Verify tenant.
        if claims.get("tid") != TENANT_ID:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid tenant.",
            )

        # Verify delegated permission.
        scopes = claims.get("scp", "").split()

        if "access_as_user" not in scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Required API permission is missing.",
            )

        # Only allow our registered React frontend.
        if claims.get("azp") != settings.entra_web_client_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unauthorized client application.",
            )

        return {
            "user_id": claims.get("oid"),
            "tenant_id": claims.get("tid"),
            "name": claims.get("name"),
            "username": claims.get("preferred_username"),
        }

    except HTTPException:
        raise

    except (PyJWTError, Exception):
        logger.warning("Token validation failed", exc_info=True)

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
