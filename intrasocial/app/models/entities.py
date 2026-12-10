"""Object-oriented domain models for CipherStream."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,24}$")


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    """Generate a prefixed collision-resistant identifier."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class Role(str, Enum):
    """Access-control roles for platform users."""

    MEMBER = "member"
    MODERATOR = "moderator"
    ADMIN = "admin"


@dataclass
class Comment:
    """Represents a comment authored on a social post."""

    post_id: str
    author_id: str
    author_username: str
    content: str
    comment_id: str = field(default_factory=lambda: new_id("cmt"))
    created_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        cleaned = self.content.strip()
        if not cleaned:
            raise ValueError("Comment content cannot be empty.")
        if len(cleaned) > 500:
            raise ValueError("Comment content cannot exceed 500 characters.")
        self.content = cleaned

    def to_dict(self) -> dict[str, Any]:
        return {
            "comment_id": self.comment_id,
            "post_id": self.post_id,
            "author_id": self.author_id,
            "author_username": self.author_username,
            "content": self.content,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Comment:
        return cls(
            comment_id=data["comment_id"],
            post_id=data["post_id"],
            author_id=data["author_id"],
            author_username=data["author_username"],
            content=data["content"],
            created_at=data["created_at"],
        )


@dataclass
class Post:
    """Represents a social feed post with optional media, poll, code, likes, reposts, bookmarks, and comments."""

    author_id: str
    author_username: str
    author_display_name: str
    content: str
    tags: list[str] = field(default_factory=list)
    media_filename: str | None = None
    post_type: str = "text"
    code_snippet: str | None = None
    code_lang: str | None = None
    file_filename: str | None = None
    file_original_name: str | None = None
    audience: str = "lan_only"
    liked_by: list[str] = field(default_factory=list)
    reposted_by: list[str] = field(default_factory=list)
    bookmarked_by: list[str] = field(default_factory=list)
    poll: dict[str, Any] | None = None
    comments: list[Comment] = field(default_factory=list)
    post_id: str = field(default_factory=lambda: new_id("pst"))
    created_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        cleaned = self.content.strip()
        if not cleaned:
            raise ValueError("Post content cannot be empty.")
        if len(cleaned) > 2000:
            raise ValueError("Post content cannot exceed 2000 characters.")
        self.content = cleaned
        self.tags = self._normalize_tags(self.tags)

    @staticmethod
    def _normalize_tags(raw_tags: list[str]) -> list[str]:
        normalized: list[str] = []
        seen: set[str] = set()
        for tag in raw_tags:
            clean = re.sub(r"[^a-zA-Z0-9_-]", "", tag.strip().lower())
            if clean and clean not in seen:
                seen.add(clean)
                normalized.append(clean[:24])
            if len(normalized) >= 5:
                break
        return normalized

    @property
    def like_count(self) -> int:
        return len(self.liked_by)

    @property
    def comment_count(self) -> int:
        return len(self.comments)

    def toggle_like(self, user_id: str) -> bool:
        """Toggle a user's like on this post; returns True if now liked."""
        if user_id in self.liked_by:
            self.liked_by.remove(user_id)
            return False
        self.liked_by.append(user_id)
        return True

    def add_comment(self, comment: Comment) -> None:
        """Attach a validated Comment to this post."""
        if comment.post_id != self.post_id:
            raise ValueError("Comment post_id does not match target post.")
        self.comments.append(comment)

    def matches(self, tag: str | None = None, query: str | None = None) -> bool:
        """Check whether the post matches optional tag and text filters."""
        if tag:
            normalized_tag = tag.strip().lower()
            if normalized_tag not in self.tags:
                return False
        if query:
            needle = query.strip().lower()
            haystack = " ".join(
                [self.content, self.author_username, self.author_display_name, *self.tags]
            ).lower()
            if needle not in haystack:
                return False
        return True

    def to_dict(self, viewer_id: str | None = None) -> dict[str, Any]:
        poll_out: dict[str, Any] | None = None
        if self.poll:
            voters = self.poll.get("voters", {})
            poll_out = {
                "poll_id": self.poll["poll_id"],
                "question": self.poll["question"],
                "total_votes": self.poll.get("total_votes", 0),
                "viewer_vote_index": voters.get(viewer_id) if viewer_id else None,
                "options": self.poll.get("options", []),
            }
        return {
            "post_id": self.post_id,
            "author_id": self.author_id,
            "author_username": self.author_username,
            "author_display_name": self.author_display_name,
            "content": self.content,
            "tags": list(self.tags),
            "post_type": self.post_type,
            "media_filename": self.media_filename,
            "media_url": f"/api/media/{self.media_filename}" if self.media_filename else None,
            "code_snippet": self.code_snippet,
            "code_lang": self.code_lang,
            "file_filename": self.file_filename,
            "file_original_name": self.file_original_name,
            "file_url": f"/api/media/{self.file_filename}" if self.file_filename else None,
            "audience": self.audience,
            "like_count": self.like_count,
            "liked_by_viewer": bool(viewer_id and viewer_id in self.liked_by),
            "liked_by": list(self.liked_by),
            "repost_count": len(self.reposted_by),
            "reposted_by_viewer": bool(viewer_id and viewer_id in self.reposted_by),
            "bookmark_count": len(self.bookmarked_by),
            "bookmarked_by_viewer": bool(viewer_id and viewer_id in self.bookmarked_by),
            "poll": poll_out,
            "comment_count": self.comment_count,
            "comments": [c.to_dict() for c in self.comments],
            "created_at": self.created_at,
        }


@dataclass
class User:
    """Represents a registered internal LAN user with department, RBAC role, and E2EE key material."""

    username: str
    display_name: str
    password_hash: str
    public_key_pem: str
    encrypted_private_key: str
    key_salt: str
    key_nonce: str
    role: Role = Role.MEMBER
    department: str = "General"
    bio: str = ""
    user_id: str = field(default_factory=lambda: new_id("usr"))
    created_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        self.username = self.username.strip().lower()
        if not USERNAME_PATTERN.match(self.username):
            raise ValueError(
                "Username must be 3-24 characters using letters, numbers, or underscores."
            )
        self.display_name = self.display_name.strip() or self.username
        if len(self.display_name) > 60:
            raise ValueError("Display name cannot exceed 60 characters.")
        self.department = (self.department.strip() or "General")[:40]
        self.bio = self.bio.strip()[:280]
        if not isinstance(self.role, Role):
            self.role = Role(str(self.role))

    @property
    def key_fingerprint(self) -> str:
        """Short SHA-256 fingerprint of the user's RSA public key for identity verification."""
        digest = hashlib.sha256(self.public_key_pem.encode("utf-8")).hexdigest()
        return ":".join(digest[i : i + 4].upper() for i in range(0, 24, 4))

    def has_role(self, *roles: Role | str) -> bool:
        allowed = {r if isinstance(r, Role) else Role(r) for r in roles}
        return self.role in allowed

    def can_modify_post(self, post: Post) -> bool:
        """Users can modify their own posts; moderators and admins can moderate any post."""
        return post.author_id == self.user_id or self.has_role(Role.MODERATOR, Role.ADMIN)

    def update_profile(
        self,
        display_name: str | None = None,
        bio: str | None = None,
        department: str | None = None,
    ) -> None:
        if display_name is not None:
            cleaned_name = display_name.strip()
            if not cleaned_name:
                raise ValueError("Display name cannot be empty.")
            if len(cleaned_name) > 60:
                raise ValueError("Display name cannot exceed 60 characters.")
            self.display_name = cleaned_name
        if department is not None:
            self.department = (department.strip() or "General")[:40]
        if bio is not None:
            self.bio = bio.strip()[:280]

    def to_public_dict(self) -> dict[str, Any]:
        """Return safe public user profile without secrets or password hash."""
        return {
            "user_id": self.user_id,
            "username": self.username,
            "display_name": self.display_name,
            "department": self.department,
            "bio": self.bio,
            "role": self.role.value,
            "public_key_pem": self.public_key_pem,
            "key_fingerprint": self.key_fingerprint,
            "created_at": self.created_at,
        }

    def to_key_bundle(self) -> dict[str, str]:
        """Return encrypted private key material unlocked only by the user's password client-side."""
        return {
            "public_key_pem": self.public_key_pem,
            "encrypted_private_key": self.encrypted_private_key,
            "key_salt": self.key_salt,
            "key_nonce": self.key_nonce,
        }


@dataclass
class Message:
    """Represents an end-to-end encrypted direct message envelope."""

    sender_id: str
    sender_username: str
    recipient_id: str
    recipient_username: str
    ciphertext_b64: str
    nonce_b64: str
    aes_key_recipient_b64: str
    aes_key_sender_b64: str
    signature_b64: str
    algorithm: str = "RSA-OAEP-2048 + AES-256-GCM + RSA-PSS"
    message_id: str = field(default_factory=lambda: new_id("msg"))
    created_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        if self.sender_id == self.recipient_id:
            raise ValueError("Sender and recipient cannot be the same user.")
        if not self.ciphertext_b64 or not self.nonce_b64:
            raise ValueError("Encrypted message payload and nonce are required.")

    def is_participant(self, user_id: str) -> bool:
        return user_id in (self.sender_id, self.recipient_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "sender_id": self.sender_id,
            "sender_username": self.sender_username,
            "recipient_id": self.recipient_id,
            "recipient_username": self.recipient_username,
            "ciphertext_b64": self.ciphertext_b64,
            "nonce_b64": self.nonce_b64,
            "aes_key_recipient_b64": self.aes_key_recipient_b64,
            "aes_key_sender_b64": self.aes_key_sender_b64,
            "signature_b64": self.signature_b64,
            "algorithm": self.algorithm,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Message:
        return cls(
            message_id=data["message_id"],
            sender_id=data["sender_id"],
            sender_username=data["sender_username"],
            recipient_id=data["recipient_id"],
            recipient_username=data["recipient_username"],
            ciphertext_b64=data["ciphertext_b64"],
            nonce_b64=data["nonce_b64"],
            aes_key_recipient_b64=data["aes_key_recipient_b64"],
            aes_key_sender_b64=data["aes_key_sender_b64"],
            signature_b64=data["signature_b64"],
            algorithm=data.get("algorithm", "RSA-OAEP-2048 + AES-256-GCM + RSA-PSS"),
            created_at=data["created_at"],
        )

