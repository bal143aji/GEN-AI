"""FastAPI REST API for user profiles, posts, E2EE messaging, and external integrations."""

from __future__ import annotations

import base64
import io
import re
import socket
import uuid
from pathlib import Path
from typing import Any

import jwt
from fastapi import (
    Depends,
    FastAPI,
    File,
    Header,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from app.config import MEDIA_DIR, get_lan_ip, settings
from app.models.entities import Comment, Message, Post, Role, User
from app.security.crypto import (
    E2EECrypto,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.security.decorators import (
    AuthContext,
    AuthenticationError,
    AuthorizationError,
    audit_log,
    require_auth,
    require_owner_or_role,
    require_role,
)
from app.services.async_client import fetch_external_briefing
from app.services.feed_generator import get_feed_batch
from app.storage.database import DatabaseRepository


# --- Request Schemas ---


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=24)
    display_name: str = Field(..., min_length=1, max_length=60)
    password: str = Field(..., min_length=8, max_length=128)
    department: str = Field(default="General", max_length=40)
    bio: str = Field(default="", max_length=280)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=24)
    password: str = Field(..., min_length=1, max_length=128)


class UpdateProfileRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=60)
    department: str | None = Field(default=None, max_length=40)
    bio: str | None = Field(default=None, max_length=280)


class PollCreateInput(BaseModel):
    question: str = Field(..., min_length=1, max_length=200)
    options: list[str] = Field(..., min_length=2, max_length=5)


class CreatePostRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=5)
    image_b64: str | None = Field(default=None, max_length=6_000_000)
    post_type: str = Field(default="text")
    media_filename: str | None = Field(default=None)
    code_snippet: str | None = Field(default=None, max_length=5000)
    code_lang: str | None = Field(default=None, max_length=32)
    file_filename: str | None = Field(default=None)
    file_original_name: str | None = Field(default=None, max_length=120)
    audience: str = Field(default="lan_only")
    poll: PollCreateInput | None = None


class UpdatePostRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=5)


class VotePollRequest(BaseModel):
    option_index: int = Field(..., ge=0, le=10)


class CreateStoryRequest(BaseModel):
    content: str = Field(default="", max_length=280)
    bg_gradient: str = Field(default="blue", max_length=24)
    media_filename: str | None = Field(default=None)


class CreateCommentRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=500)


class SendEncryptedMessageRequest(BaseModel):
    recipient_username: str = Field(..., min_length=3, max_length=24)
    ciphertext_b64: str = Field(..., min_length=1)
    nonce_b64: str = Field(..., min_length=1)
    aes_key_recipient_b64: str = Field(..., min_length=1)
    aes_key_sender_b64: str = Field(..., min_length=1)
    signature_b64: str = Field(..., min_length=1)
    algorithm: str = Field(default="RSA-OAEP-2048 + AES-256-GCM + RSA-PSS")


# --- Decorated Service Operations ---


_SAFE_MEDIA_NAME = re.compile(r"^[a-f0-9]{24}\.(jpg|mp4|webm|pdf|txt|md|zip|docx)$")
_MAX_UPLOAD_BYTES = 4 * 1024 * 1024
_MAX_MULTIPART_BYTES = 25 * 1024 * 1024
_ALLOWED_EXT_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/jpeg",
    ".webp": "image/jpeg",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".zip": "application/zip",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class ConnectionManager:
    """In-memory WebSocket connection hub for LAN presence and real-time updates."""

    def __init__(self) -> None:
        self.active: dict[str, set[WebSocket]] = {}

    async def connect(self, username: str, ws: WebSocket) -> None:
        await ws.accept()
        self.active.setdefault(username, set()).add(ws)
        await self.broadcast({"type": "presence", "online_users": self.online_usernames()})

    async def disconnect(self, username: str, ws: WebSocket) -> None:
        conns = self.active.get(username)
        if conns:
            conns.discard(ws)
            if not conns:
                self.active.pop(username, None)
        await self.broadcast({"type": "presence", "online_users": self.online_usernames()})

    def online_usernames(self) -> list[str]:
        return sorted(self.active.keys())

    async def broadcast(self, event: dict[str, Any]) -> None:
        dead: list[tuple[str, WebSocket]] = []
        for uname, sockets in list(self.active.items()):
            for ws in list(sockets):
                try:
                    await ws.send_json(event)
                except Exception:
                    dead.append((uname, ws))
        for uname, ws in dead:
            conns = self.active.get(uname)
            if conns:
                conns.discard(ws)
                if not conns:
                    self.active.pop(uname, None)

    async def send_to_user(self, username: str, event: dict[str, Any]) -> None:
        for ws in list(self.active.get(username, set())):
            try:
                await ws.send_json(event)
            except Exception:
                pass


def _store_multipart_file(raw: bytes, original_name: str, media_dir: Path) -> tuple[str, str]:
    if len(raw) > _MAX_MULTIPART_BYTES:
        raise ValueError("File exceeds maximum allowed size of 25 MB.")
    ext = Path(original_name).suffix.lower()
    if ext not in _ALLOWED_EXT_MIME:
        raise ValueError(f"Unsupported file extension: {ext or 'none'}")
    media_dir.mkdir(parents=True, exist_ok=True)
    if ext in (".jpg", ".jpeg", ".png", ".webp"):
        try:
            with Image.open(io.BytesIO(raw)) as img:
                img.load()
                rgb = img.convert("RGB")
                rgb.thumbnail((1280, 1280))
                filename = f"{uuid.uuid4().hex[:24]}.jpg"
                rgb.save(media_dir / filename, format="JPEG", quality=88, optimize=True)
                return filename, "image"
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("Corrupted or invalid image file.") from exc
    filename = f"{uuid.uuid4().hex[:24]}{ext}"
    (media_dir / filename).write_bytes(raw)
    kind = "video" if ext in (".mp4", ".webm") else "file"
    return filename, kind


def _sanitize_and_store_image(image_b64: str, media_dir: Path) -> str:
    """Validate, strip EXIF metadata, resize, and store an uploaded image as JPEG."""
    try:
        raw = base64.b64decode(image_b64, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 image payload.") from exc
    if len(raw) > _MAX_UPLOAD_BYTES:
        raise ValueError("Image exceeds maximum allowed size of 4 MB.")
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            rgb = img.convert("RGB")
            rgb.thumbnail((1080, 1080))
            media_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{uuid.uuid4().hex[:24]}.jpg"
            target = media_dir / filename
            rgb.save(target, format="JPEG", quality=88, optimize=True)
            return filename
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Unsupported or corrupted image file.") from exc


class PlatformService:
    """Domain service protected by authentication, RBAC, ownership, and audit decorators."""

    def __init__(self, repo: DatabaseRepository, media_dir: Path = MEDIA_DIR) -> None:
        self.repo = repo
        self.media_dir = media_dir

    def _resolve_post_owner(self, ctx: AuthContext, post_id: str) -> str | None:
        post = self.repo.get_post(post_id)
        if post is None:
            raise LookupError("Post not found.")
        return post.author_id

    @require_auth
    def get_me(self, ctx: AuthContext) -> dict[str, Any]:
        assert ctx.user is not None
        return ctx.user.to_public_dict()

    @require_auth
    def list_users(self, ctx: AuthContext, online_users: set[str] | None = None) -> list[dict[str, Any]]:
        assert ctx.user is not None
        following_ids = self.repo.get_following_ids(ctx.user.user_id)
        follower_counts = self.repo.get_follower_counts()
        online = online_users or set()
        results: list[dict[str, Any]] = []
        for u in self.repo.list_users():
            pub = u.to_public_dict()
            pub["following_by_viewer"] = u.user_id in following_ids
            pub["followers_count"] = follower_counts.get(u.user_id, 0)
            pub["is_online"] = u.username in online or u.user_id == ctx.user.user_id
            results.append(pub)
        return results

    @require_auth
    def get_public_profile(self, ctx: AuthContext, username: str) -> dict[str, Any]:
        user = self.repo.get_user_by_username(username)
        if not user:
            raise LookupError("User not found.")
        return user.to_public_dict()

    @require_auth
    @audit_log("PROFILE_UPDATED")
    def update_own_profile(
        self,
        ctx: AuthContext,
        display_name: str | None,
        bio: str | None,
        department: str | None = None,
    ) -> dict[str, Any]:
        assert ctx.user is not None
        ctx.user.update_profile(
            display_name=display_name, bio=bio, department=department
        )
        self.repo.update_user_profile(ctx.user)
        return ctx.user.to_public_dict()

    @require_auth
    def get_feed(
        self,
        ctx: AuthContext,
        cursor: int,
        batch_size: int,
        tag: str | None,
        query: str | None,
        tab: str = "for_you",
    ) -> dict[str, Any]:
        assert ctx.user is not None
        author_ids: set[str] | None = None
        if tab == "following":
            author_ids = self.repo.get_following_ids(ctx.user.user_id) | {ctx.user.user_id}
        batch = get_feed_batch(
            self.repo,
            cursor=cursor,
            batch_size=batch_size,
            tag=tag,
            query=query,
            author_ids=author_ids,
        )
        return {
            "posts": [p.to_dict(viewer_id=ctx.user.user_id) for p in batch.posts],
            "offset": batch.offset,
            "next_offset": batch.next_offset,
            "has_more": batch.has_more,
            "total_posts": self.repo.count_posts(),
        }

    @require_auth
    @audit_log("POST_CREATED")
    def create_post(
        self,
        ctx: AuthContext,
        content: str,
        tags: list[str],
        image_b64: str | None = None,
        post_type: str = "text",
        media_filename: str | None = None,
        code_snippet: str | None = None,
        code_lang: str | None = None,
        file_filename: str | None = None,
        file_original_name: str | None = None,
        audience: str = "lan_only",
        poll_input: PollCreateInput | None = None,
    ) -> dict[str, Any]:
        assert ctx.user is not None
        resolved_media = media_filename
        if image_b64:
            resolved_media = _sanitize_and_store_image(image_b64, self.media_dir)
            post_type = "image"
        if resolved_media and not _SAFE_MEDIA_NAME.match(resolved_media):
            raise ValueError("Invalid media reference.")
        if file_filename and not _SAFE_MEDIA_NAME.match(file_filename):
            raise ValueError("Invalid file reference.")
        poll_dict: dict[str, Any] | None = None
        if poll_input:
            post_type = "poll"
            poll_dict = {
                "poll_id": f"pol_{uuid.uuid4().hex[:12]}",
                "question": poll_input.question.strip(),
                "options": [{"text": opt.strip()} for opt in poll_input.options if opt.strip()],
            }
            if len(poll_dict["options"]) < 2:
                raise ValueError("Poll requires at least 2 non-empty options.")
        elif code_snippet and code_snippet.strip():
            post_type = "code"

        post = Post(
            author_id=ctx.user.user_id,
            author_username=ctx.user.username,
            author_display_name=ctx.user.display_name,
            content=content,
            tags=tags,
            media_filename=resolved_media,
            post_type=post_type,
            code_snippet=code_snippet,
            code_lang=code_lang or "python",
            file_filename=file_filename,
            file_original_name=file_original_name,
            audience=audience,
            poll=poll_dict,
        )
        self.repo.create_post(post)
        hydrated = self.repo.get_post(post.post_id) or post
        return hydrated.to_dict(viewer_id=ctx.user.user_id)

    @require_auth
    @require_owner_or_role(_resolve_post_owner, Role.MODERATOR, Role.ADMIN)
    @audit_log("POST_UPDATED")
    def update_post(
        self, ctx: AuthContext, post_id: str, content: str, tags: list[str]
    ) -> dict[str, Any]:
        assert ctx.user is not None
        updated = self.repo.update_post(post_id=post_id, content=content, tags=tags)
        if not updated:
            raise LookupError("Post not found.")
        return updated.to_dict(viewer_id=ctx.user.user_id)

    @require_auth
    @require_owner_or_role(_resolve_post_owner, Role.MODERATOR, Role.ADMIN)
    @audit_log("POST_DELETED")
    def delete_post(self, ctx: AuthContext, post_id: str) -> dict[str, Any]:
        deleted = self.repo.delete_post(post_id)
        if not deleted:
            raise LookupError("Post not found.")
        return {"deleted": True, "post_id": post_id}

    @require_auth
    def toggle_like(self, ctx: AuthContext, post_id: str) -> dict[str, Any]:
        assert ctx.user is not None
        post = self.repo.get_post(post_id)
        if not post:
            raise LookupError("Post not found.")
        liked, like_count = self.repo.toggle_like(post_id, ctx.user.user_id)
        if liked and post.author_id != ctx.user.user_id:
            self.repo.create_notification(
                post.author_id,
                ctx.user.username,
                "like",
                f"@{ctx.user.username} liked your post",
                post_id=post_id,
            )
        return {"post_id": post_id, "liked": liked, "like_count": like_count}

    @require_auth
    @audit_log("COMMENT_CREATED")
    def add_comment(
        self, ctx: AuthContext, post_id: str, content: str
    ) -> dict[str, Any]:
        assert ctx.user is not None
        post = self.repo.get_post(post_id)
        if not post:
            raise LookupError("Post not found.")
        comment = Comment(
            post_id=post_id,
            author_id=ctx.user.user_id,
            author_username=ctx.user.username,
            content=content,
        )
        self.repo.add_comment(comment)
        if post.author_id != ctx.user.user_id:
            self.repo.create_notification(
                post.author_id,
                ctx.user.username,
                "comment",
                f"@{ctx.user.username} commented on your post",
                post_id=post_id,
            )
        return comment.to_dict()

    @require_auth
    def toggle_repost(self, ctx: AuthContext, post_id: str) -> dict[str, Any]:
        assert ctx.user is not None
        post = self.repo.get_post(post_id)
        if not post:
            raise LookupError("Post not found.")
        reposted, repost_count = self.repo.toggle_repost(post_id, ctx.user.user_id)
        if reposted and post.author_id != ctx.user.user_id:
            self.repo.create_notification(
                post.author_id,
                ctx.user.username,
                "repost",
                f"@{ctx.user.username} reposted your post",
                post_id=post_id,
            )
        return {"post_id": post_id, "reposted": reposted, "repost_count": repost_count}

    @require_auth
    def toggle_bookmark(self, ctx: AuthContext, post_id: str) -> dict[str, Any]:
        assert ctx.user is not None
        post = self.repo.get_post(post_id)
        if not post:
            raise LookupError("Post not found.")
        bookmarked, bookmark_count = self.repo.toggle_bookmark(post_id, ctx.user.user_id)
        return {
            "post_id": post_id,
            "bookmarked": bookmarked,
            "bookmark_count": bookmark_count,
        }

    @require_auth
    def get_bookmarks(self, ctx: AuthContext) -> list[dict[str, Any]]:
        assert ctx.user is not None
        return [
            p.to_dict(viewer_id=ctx.user.user_id)
            for p in self.repo.get_bookmarked_posts(ctx.user.user_id)
        ]

    @require_auth
    def vote_poll(
        self, ctx: AuthContext, post_id: str, option_index: int
    ) -> dict[str, Any]:
        assert ctx.user is not None
        updated = self.repo.vote_poll(post_id, ctx.user.user_id, option_index)
        if not updated:
            raise LookupError("Post not found.")
        return updated.to_dict(viewer_id=ctx.user.user_id)

    @require_auth
    def toggle_follow(self, ctx: AuthContext, target_username: str) -> dict[str, Any]:
        assert ctx.user is not None
        target = self.repo.get_user_by_username(target_username)
        if not target:
            raise LookupError("User not found.")
        following = self.repo.toggle_follow(ctx.user.user_id, target.user_id)
        if following:
            self.repo.create_notification(
                target.user_id,
                ctx.user.username,
                "follow",
                f"@{ctx.user.username} started following you",
            )
        return {"username": target.username, "following": following}

    @require_auth
    @audit_log("E2EE_MESSAGE_SENT")
    def send_encrypted_message(
        self, ctx: AuthContext, payload: SendEncryptedMessageRequest
    ) -> dict[str, Any]:
        assert ctx.user is not None
        recipient = self.repo.get_user_by_username(payload.recipient_username)
        if not recipient:
            raise LookupError("Recipient user not found.")
        msg = Message(
            sender_id=ctx.user.user_id,
            sender_username=ctx.user.username,
            recipient_id=recipient.user_id,
            recipient_username=recipient.username,
            ciphertext_b64=payload.ciphertext_b64,
            nonce_b64=payload.nonce_b64,
            aes_key_recipient_b64=payload.aes_key_recipient_b64,
            aes_key_sender_b64=payload.aes_key_sender_b64,
            signature_b64=payload.signature_b64,
            algorithm=payload.algorithm,
        )
        self.repo.save_message(msg)
        return msg.to_dict()

    @require_auth
    def get_encrypted_thread(
        self, ctx: AuthContext, peer_username: str
    ) -> dict[str, Any]:
        assert ctx.user is not None
        peer = self.repo.get_user_by_username(peer_username)
        if not peer:
            raise LookupError("Peer user not found.")
        if peer.user_id == ctx.user.user_id:
            raise ValueError("Cannot open a direct message thread with yourself.")
        messages = self.repo.get_thread_messages(ctx.user.user_id, peer.user_id)
        return {
            "peer": peer.to_public_dict(),
            "messages": [m.to_dict() for m in messages],
        }

    @require_auth
    def get_inbox(self, ctx: AuthContext) -> list[dict[str, Any]]:
        assert ctx.user is not None
        return self.repo.get_inbox_summary(ctx.user.user_id)

    @require_auth
    async def get_external_briefing(self, ctx: AuthContext) -> dict[str, Any]:
        external = await fetch_external_briefing(timeout=settings.external_timeout_seconds)
        return {
            "platform_metrics": {
                "users_count": len(self.repo.list_users()),
                "posts_count": self.repo.count_posts(),
                "encrypted_messages_count": self.repo.count_messages(),
            },
            "external_integrations": external,
        }

    @require_auth
    @require_role(Role.ADMIN)
    def get_audit_logs(self, ctx: AuthContext, limit: int = 50) -> list[dict[str, str]]:
        return self.repo.get_audit_logs(limit=limit)

    @require_auth
    def get_lan_info(self, ctx: AuthContext) -> dict[str, Any]:
        lan_ip = get_lan_ip()
        return {
            "app_name": settings.app_name,
            "hostname": socket.gethostname(),
            "lan_ip": lan_ip,
            "web_port": settings.web_port,
            "api_port": settings.api_port,
            "web_url": f"http://{lan_ip}:{settings.web_port}",
            "api_url": f"http://{lan_ip}:{settings.api_port}",
            "api_docs_url": f"http://{lan_ip}:{settings.api_port}/docs",
            "users_count": len(self.repo.list_users()),
            "posts_count": self.repo.count_posts(),
            "encrypted_messages_count": self.repo.count_messages(),
        }


def create_app(
    db_path: Path | str | None = None,
    media_dir: Path | str | None = None,
) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_db = Path(db_path) if db_path else settings.db_path
    resolved_media = Path(media_dir) if media_dir else (resolved_db.parent / "media")
    resolved_media.mkdir(parents=True, exist_ok=True)
    repo = DatabaseRepository(resolved_db)
    repo.seed_demo_data_if_empty()
    service = PlatformService(repo, media_dir=resolved_media)
    hub = ConnectionManager()

    application = FastAPI(
        title="IntraSocial REST API",
        version="1.0.0",
        description="LAN-based internal social media and E2EE messaging API",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origin_regex=(
            r"^https?://(localhost|127\.0\.0\.1|"
            r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
            r"192\.168\.\d{1,3}\.\d{1,3}|"
            r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3})(:\d+)?$"
        ),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.state.repo = repo
    application.state.service = service

    @application.exception_handler(AuthenticationError)
    async def _auth_err(_: Request, exc: AuthenticationError) -> JSONResponse:
        return JSONResponse(status_code=401, content={"detail": str(exc)})

    @application.exception_handler(AuthorizationError)
    async def _authz_err(_: Request, exc: AuthorizationError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @application.exception_handler(ValueError)
    async def _val_err(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @application.exception_handler(LookupError)
    async def _lookup_err(_: Request, exc: LookupError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    def get_auth_context(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> AuthContext:
        client_ip = request.client.host if request.client else "127.0.0.1"
        user: User | None = None
        if authorization:
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise AuthenticationError("Invalid Authorization header format.")
            try:
                claims = decode_access_token(token)
            except jwt.ExpiredSignatureError as exc:
                raise AuthenticationError("Session token expired. Please sign in again.") from exc
            except jwt.PyJWTError as exc:
                raise AuthenticationError("Invalid authentication token.") from exc

            user = repo.get_user_by_id(str(claims.get("sub", "")))
            if not user:
                raise AuthenticationError("Authenticated user no longer exists.")

        return AuthContext(
            user=user,
            audit_writer=repo.write_audit_log,
            client_ip=client_ip,
        )

    @application.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": settings.app_name,
            "e2ee_suite": "RSA-OAEP-2048 + AES-256-GCM + RSA-PSS",
            "password_kdf": "Argon2id + PBKDF2-HMAC-SHA256",
        }

    @application.post("/api/auth/register", status_code=201)
    def register(payload: RegisterRequest) -> dict[str, Any]:
        username = payload.username.strip().lower()
        if repo.get_user_by_username(username):
            raise ValueError("Username is already registered.")
        pw_hash = hash_password(payload.password)
        bundle = E2EECrypto.generate_user_keypair(payload.password, username)
        user = User(
            username=username,
            display_name=payload.display_name,
            department=payload.department,
            bio=payload.bio,
            role=Role.MEMBER,
            password_hash=pw_hash,
            public_key_pem=bundle.public_key_pem,
            encrypted_private_key=bundle.encrypted_private_key,
            key_salt=bundle.key_salt,
            key_nonce=bundle.key_nonce,
        )
        repo.create_user(user)
        repo.write_audit_log(user.username, "USER_REGISTERED", "role=member")
        token = create_access_token(user.user_id, user.username, user.role.value)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user.to_public_dict(),
            "key_bundle": user.to_key_bundle(),
        }

    @application.post("/api/auth/login")
    def login(payload: LoginRequest, request: Request) -> dict[str, Any]:
        username = payload.username.strip().lower()
        user = repo.get_user_by_username(username)
        client_ip = request.client.host if request.client else "127.0.0.1"
        if not user or not verify_password(payload.password, user.password_hash):
            repo.write_audit_log(username or "anonymous", "LOGIN_FAILED", f"ip={client_ip}")
            raise AuthenticationError("Invalid username or password.")

        repo.write_audit_log(user.username, "LOGIN_SUCCESS", f"ip={client_ip}")
        token = create_access_token(user.user_id, user.username, user.role.value)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user.to_public_dict(),
            "key_bundle": user.to_key_bundle(),
        }

    @application.get("/api/users")
    def list_users(ctx: AuthContext = Depends(get_auth_context)) -> list[dict[str, Any]]:
        return service.list_users(ctx=ctx, online_users=set(hub.online_usernames()))

    @application.get("/api/users/me")
    def get_me(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, Any]:
        return service.get_me(ctx=ctx)

    @application.patch("/api/users/me")
    def update_me(
        payload: UpdateProfileRequest,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.update_own_profile(
            ctx=ctx,
            display_name=payload.display_name,
            bio=payload.bio,
            department=payload.department,
        )

    @application.get("/api/users/{username}")
    def get_user_profile(
        username: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.get_public_profile(ctx=ctx, username=username)

    @application.get("/api/posts/feed")
    def get_feed(
        cursor: int = Query(default=0, ge=0),
        batch_size: int = Query(default=settings.default_feed_batch_size, ge=1, le=50),
        tag: str | None = Query(default=None),
        q: str | None = Query(default=None),
        tab: str = Query(default="for_you"),
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.get_feed(
            ctx=ctx,
            cursor=cursor,
            batch_size=batch_size,
            tag=tag,
            query=q,
            tab=tab,
        )

    @application.post("/api/posts", status_code=201)
    async def create_post(
        payload: CreatePostRequest,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        post = service.create_post(
            ctx=ctx,
            content=payload.content,
            tags=payload.tags,
            image_b64=payload.image_b64,
            post_type=payload.post_type,
            media_filename=payload.media_filename,
            code_snippet=payload.code_snippet,
            code_lang=payload.code_lang,
            file_filename=payload.file_filename,
            file_original_name=payload.file_original_name,
            audience=payload.audience,
            poll_input=payload.poll,
        )
        await hub.broadcast({"type": "new_post", "post_id": post["post_id"]})
        return post

    @application.patch("/api/posts/{post_id}")
    def update_post(
        post_id: str,
        payload: UpdatePostRequest,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.update_post(
            ctx=ctx, post_id=post_id, content=payload.content, tags=payload.tags
        )

    @application.post("/api/media/upload", status_code=201)
    async def upload_media(
        file: UploadFile = File(...),
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, str]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        raw = await file.read()
        original_name = file.filename or "upload.bin"
        stored_name, kind = _store_multipart_file(raw, original_name, resolved_media)
        return {
            "filename": stored_name,
            "original_name": original_name,
            "kind": kind,
            "url": f"/api/media/{stored_name}",
        }

    @application.get("/api/media/{filename}")
    def get_media(filename: str) -> FileResponse:
        if not _SAFE_MEDIA_NAME.match(filename):
            raise ValueError("Invalid media identifier.")
        target = resolved_media / filename
        if not target.is_file():
            raise LookupError("Media file not found.")
        ext = target.suffix.lower()
        return FileResponse(target, media_type=_ALLOWED_EXT_MIME.get(ext, "application/octet-stream"))

    @application.delete("/api/posts/{post_id}")
    def delete_post(
        post_id: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.delete_post(ctx=ctx, post_id=post_id)

    @application.post("/api/posts/{post_id}/like")
    def toggle_like(
        post_id: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.toggle_like(ctx=ctx, post_id=post_id)

    @application.post("/api/posts/{post_id}/comments", status_code=201)
    def add_comment(
        post_id: str,
        payload: CreateCommentRequest,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.add_comment(ctx=ctx, post_id=post_id, content=payload.content)

    @application.post("/api/posts/{post_id}/repost")
    def toggle_repost(
        post_id: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.toggle_repost(ctx=ctx, post_id=post_id)

    @application.post("/api/posts/{post_id}/bookmark")
    def toggle_bookmark(
        post_id: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.toggle_bookmark(ctx=ctx, post_id=post_id)

    @application.post("/api/posts/{post_id}/vote")
    def vote_poll(
        post_id: str,
        payload: VotePollRequest,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.vote_poll(ctx=ctx, post_id=post_id, option_index=payload.option_index)

    @application.get("/api/bookmarks")
    def get_bookmarks(ctx: AuthContext = Depends(get_auth_context)) -> list[dict[str, Any]]:
        return service.get_bookmarks(ctx=ctx)

    @application.post("/api/users/{username}/follow")
    def toggle_follow(
        username: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.toggle_follow(ctx=ctx, target_username=username)

    @application.get("/api/stories")
    def list_stories(ctx: AuthContext = Depends(get_auth_context)) -> list[dict[str, Any]]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        return repo.list_stories()

    @application.post("/api/stories", status_code=201)
    def create_story(
        payload: CreateStoryRequest,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        return repo.create_story(
            author_id=ctx.user.user_id,
            content=payload.content,
            bg_gradient=payload.bg_gradient,
            media_filename=payload.media_filename,
        )

    @application.get("/api/notifications")
    def get_notifications(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, Any]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        return repo.list_notifications(ctx.user.user_id)

    @application.post("/api/notifications/read")
    def mark_notifications_read(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, bool]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        repo.mark_notifications_read(ctx.user.user_id)
        return {"ok": True}

    @application.get("/api/communities")
    def get_communities(ctx: AuthContext = Depends(get_auth_context)) -> list[dict[str, Any]]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        return repo.list_communities(ctx.user.user_id)

    @application.post("/api/communities/{community_id}/join")
    def toggle_community(
        community_id: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        joined = repo.toggle_community(community_id, ctx.user.user_id)
        return {"community_id": community_id, "joined": joined}

    @application.get("/api/trends")
    def get_trends(ctx: AuthContext = Depends(get_auth_context)) -> list[dict[str, Any]]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        return repo.get_trending_tags(limit=8)

    @application.get("/api/lan/pulse")
    def get_lan_pulse(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, Any]:
        if ctx.user is None:
            raise AuthenticationError("Authentication required.")
        users = service.list_users(ctx=ctx, online_users=set(hub.online_usernames()))
        online = [u for u in users if u["is_online"]]
        return {
            "online_count": len(online),
            "total_users": len(users),
            "online_users": online,
        }

    @application.post("/api/messages", status_code=201)
    async def send_message(
        payload: SendEncryptedMessageRequest,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        msg = service.send_encrypted_message(ctx=ctx, payload=payload)
        await hub.send_to_user(
            payload.recipient_username,
            {
                "type": "new_message",
                "sender_username": msg["sender_username"],
                "message": msg,
            },
        )
        return msg

    @application.get("/api/messages/inbox")
    def get_inbox(ctx: AuthContext = Depends(get_auth_context)) -> list[dict[str, Any]]:
        return service.get_inbox(ctx=ctx)

    @application.get("/api/messages/thread/{peer_username}")
    def get_thread(
        peer_username: str,
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return service.get_encrypted_thread(ctx=ctx, peer_username=peer_username)

    @application.get("/api/integrations/briefing")
    async def get_briefing(
        ctx: AuthContext = Depends(get_auth_context),
    ) -> dict[str, Any]:
        return await service.get_external_briefing(ctx=ctx)

    @application.get("/api/admin/audit")
    def get_audit(
        limit: int = Query(default=30, ge=1, le=200),
        ctx: AuthContext = Depends(get_auth_context),
    ) -> list[dict[str, str]]:
        return service.get_audit_logs(ctx=ctx, limit=limit)

    @application.get("/api/lan/info")
    def get_lan_info(ctx: AuthContext = Depends(get_auth_context)) -> dict[str, Any]:
        return service.get_lan_info(ctx=ctx)

    @application.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)) -> None:
        try:
            claims = decode_access_token(token)
            user = repo.get_user_by_id(str(claims.get("sub", "")))
        except Exception:
            await websocket.close(code=1008)
            return
        if not user:
            await websocket.close(code=1008)
            return
        await hub.connect(user.username, websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            await hub.disconnect(user.username, websocket)

    dist_dir = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if (dist_dir / "assets").is_dir():
        application.mount(
            "/assets",
            StaticFiles(directory=str(dist_dir / "assets")),
            name="frontend-assets",
        )

    @application.get("/")
    def serve_frontend() -> FileResponse:
        index_file = dist_dir / "index.html"
        if not index_file.is_file():
            raise LookupError("Frontend bundle not built. Run 'npm run build' in frontend/.")
        return FileResponse(index_file, media_type="text/html")

    return application


app = create_app()
