"""Interactive OIDC login, callback, and logout routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import RedirectResponse, Response

from learning_platform.authentication.exceptions import (
    AuthenticationUnavailableError,
    InvalidCredentialsError,
)

router = APIRouter(prefix="/auth", tags=["authentication"])

_TRANSACTION_COOKIE = "lp_oidc_tx"
_SESSION_COOKIE = "lp_session"
_CSRF_COOKIE = "lp_csrf"


@router.get("/login", include_in_schema=False)
async def login(request: Request, return_to: str = "/") -> RedirectResponse:
    """Start an external OIDC authorization-code login."""
    service = getattr(request.app.state, "interactive_oidc_service", None)
    if service is None:
        raise HTTPException(status_code=404, detail="Interactive login is disabled")
    try:
        authorization_url, transaction_cookie = await service.begin_login(return_to)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=400, detail="Invalid login destination") from exc
    except AuthenticationUnavailableError as exc:
        raise HTTPException(status_code=503, detail="Identity provider is unavailable") from exc
    settings = request.app.state.settings
    response = RedirectResponse(authorization_url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        _TRANSACTION_COOKIE,
        transaction_cookie,
        max_age=settings.oidc_login_state_ttl_seconds,
        httponly=True,
        secure=settings.oidc_cookie_secure,
        samesite="lax",
        path="/auth/callback",
    )
    return response


@router.get("/callback", include_in_schema=False)
async def callback(request: Request) -> RedirectResponse:
    """Consume OIDC callback state and establish an LP-owned session."""
    service = getattr(request.app.state, "interactive_oidc_service", None)
    if service is None:
        raise HTTPException(status_code=404, detail="Interactive login is disabled")
    if request.query_params.get("error"):
        raise HTTPException(status_code=401, detail="OIDC authentication was rejected")
    code = request.query_params.get("code", "")
    state = request.query_params.get("state", "")
    transaction_cookie = request.cookies.get(_TRANSACTION_COOKIE, "")
    try:
        result = await service.complete_login(code, state, transaction_cookie)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=401, detail="OIDC callback is invalid") from exc
    except AuthenticationUnavailableError as exc:
        raise HTTPException(status_code=503, detail="Identity provider is unavailable") from exc

    previous_session = request.cookies.get(_SESSION_COOKIE, "")
    if previous_session:
        await service.logout(previous_session)
    settings = request.app.state.settings
    response = RedirectResponse(result.return_to, status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        _SESSION_COOKIE,
        result.session_token,
        max_age=settings.oidc_session_absolute_ttl_seconds,
        httponly=True,
        secure=settings.oidc_cookie_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        _CSRF_COOKIE,
        result.csrf_token,
        max_age=settings.oidc_session_absolute_ttl_seconds,
        httponly=False,
        secure=settings.oidc_cookie_secure,
        samesite="lax",
        path="/",
    )
    response.delete_cookie(_TRANSACTION_COOKIE, path="/auth/callback")
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def logout(request: Request) -> Response:
    """Revoke the LP session; cookie-authenticated logout requires CSRF."""
    service = getattr(request.app.state, "interactive_oidc_service", None)
    session_resolver = getattr(request.app.state, "session_resolver", None)
    if service is None or session_resolver is None:
        raise HTTPException(status_code=404, detail="Interactive login is disabled")
    try:
        await session_resolver(request)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=401, detail="LP session is invalid") from exc
    token = request.cookies.get(_SESSION_COOKIE, "")
    await service.logout(token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(_SESSION_COOKIE, path="/")
    response.delete_cookie(_CSRF_COOKIE, path="/")
    return response
