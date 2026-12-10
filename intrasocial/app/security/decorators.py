"""Python decorators for login authentication, RBAC access control, and security auditing."""

from __future__ import annotations

import functools
import inspect
from dataclasses import dataclass
from typing import Any, Callable, TypeVar

from app.models.entities import Role, User

F = TypeVar("F", bound=Callable[..., Any])


class AuthenticationError(Exception):
    """Raised when a caller is missing or has invalid authentication credentials."""


class AuthorizationError(Exception):
    """Raised when an authenticated user lacks permissions for an action."""


@dataclass
class AuthContext:
    """Execution context holding the authenticated user and optional audit callback."""

    user: User | None = None
    audit_writer: Callable[[str, str, str], None] | None = None
    client_ip: str = "127.0.0.1"


def _extract_auth_context(args: tuple[Any, ...], kwargs: dict[str, Any]) -> AuthContext:
    ctx = kwargs.get("ctx")
    if isinstance(ctx, AuthContext):
        return ctx
    for arg in args:
        if isinstance(arg, AuthContext):
            return arg
    raise AuthenticationError("Authentication context is required.")


def require_auth(func: F) -> F:
    """Decorator enforcing that a valid authenticated user is present in AuthContext."""

    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            ctx = _extract_auth_context(args, kwargs)
            if ctx.user is None:
                raise AuthenticationError("Authentication required. Please sign in.")
            return await func(*args, **kwargs)

        return async_wrapper  # type: ignore[return-value]

    @functools.wraps(func)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        ctx = _extract_auth_context(args, kwargs)
        if ctx.user is None:
            raise AuthenticationError("Authentication required. Please sign in.")
        return func(*args, **kwargs)

    return sync_wrapper  # type: ignore[return-value]


def require_role(*allowed_roles: Role | str) -> Callable[[F], F]:
    """Decorator enforcing role-based access control (RBAC) on top of authentication."""

    normalized_roles = tuple(r if isinstance(r, Role) else Role(r) for r in allowed_roles)

    def decorator(func: F) -> F:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                ctx = _extract_auth_context(args, kwargs)
                if ctx.user is None:
                    raise AuthenticationError("Authentication required.")
                if not ctx.user.has_role(*normalized_roles):
                    role_names = ", ".join(r.value for r in normalized_roles)
                    raise AuthorizationError(
                        f"Access denied. Required role: {role_names}."
                    )
                return await func(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            ctx = _extract_auth_context(args, kwargs)
            if ctx.user is None:
                raise AuthenticationError("Authentication required.")
            if not ctx.user.has_role(*normalized_roles):
                role_names = ", ".join(r.value for r in normalized_roles)
                raise AuthorizationError(
                    f"Access denied. Required role: {role_names}."
                )
            return func(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def require_owner_or_role(
    owner_resolver: Callable[..., str | None],
    *elevated_roles: Role | str,
) -> Callable[[F], F]:
    """Decorator allowing access only to the resource owner or users with an elevated role."""

    roles = tuple(r if isinstance(r, Role) else Role(r) for r in elevated_roles)

    def decorator(func: F) -> F:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                ctx = _extract_auth_context(args, kwargs)
                if ctx.user is None:
                    raise AuthenticationError("Authentication required.")
                owner_id = owner_resolver(*args, **kwargs)
                if owner_id is not None and ctx.user.user_id != owner_id and not ctx.user.has_role(*roles):
                    raise AuthorizationError(
                        "Access denied. You do not have permission to modify this resource."
                    )
                return await func(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            ctx = _extract_auth_context(args, kwargs)
            if ctx.user is None:
                raise AuthenticationError("Authentication required.")
            owner_id = owner_resolver(*args, **kwargs)
            if owner_id is not None and ctx.user.user_id != owner_id and not ctx.user.has_role(*roles):
                raise AuthorizationError(
                    "Access denied. You do not have permission to modify this resource."
                )
            return func(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def audit_log(action: str) -> Callable[[F], F]:
    """Decorator recording security-relevant actions through the AuthContext audit writer."""

    def decorator(func: F) -> F:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                result = await func(*args, **kwargs)
                try:
                    ctx = _extract_auth_context(args, kwargs)
                    if ctx.audit_writer and ctx.user:
                        detail = f"ip={ctx.client_ip}"
                        ctx.audit_writer(ctx.user.username, action, detail)
                except AuthenticationError:
                    pass
                return result

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            result = func(*args, **kwargs)
            try:
                ctx = _extract_auth_context(args, kwargs)
                if ctx.audit_writer and ctx.user:
                    detail = f"ip={ctx.client_ip}"
                    ctx.audit_writer(ctx.user.username, action, detail)
            except AuthenticationError:
                pass
            return result

        return sync_wrapper  # type: ignore[return-value]

    return decorator

