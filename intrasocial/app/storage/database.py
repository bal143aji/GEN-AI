"""SQLite repository layer with parameterized queries and deterministic demo seeding."""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.models.entities import Comment, Message, Post, Role, User, utc_now_iso
from app.security.crypto import E2EECrypto, hash_password


class DatabaseRepository:
    """Thread-safe SQLite repository managing users, posts, comments, E2EE messages, and audits."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    department TEXT NOT NULL DEFAULT 'General',
                    bio TEXT NOT NULL DEFAULT '',
                    role TEXT NOT NULL DEFAULT 'member',
                    password_hash TEXT NOT NULL,
                    public_key_pem TEXT NOT NULL,
                    encrypted_private_key TEXT NOT NULL,
                    key_salt TEXT NOT NULL,
                    key_nonce TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS posts (
                    post_id TEXT PRIMARY KEY,
                    author_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    media_filename TEXT DEFAULT NULL,
                    post_type TEXT NOT NULL DEFAULT 'text',
                    code_snippet TEXT DEFAULT NULL,
                    code_lang TEXT DEFAULT NULL,
                    file_filename TEXT DEFAULT NULL,
                    file_original_name TEXT DEFAULT NULL,
                    audience TEXT NOT NULL DEFAULT 'lan_only',
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_posts_created_at ON posts(created_at DESC);

                CREATE TABLE IF NOT EXISTS post_likes (
                    post_id TEXT NOT NULL REFERENCES posts(post_id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    PRIMARY KEY (post_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS post_reposts (
                    post_id TEXT NOT NULL REFERENCES posts(post_id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (post_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS post_bookmarks (
                    post_id TEXT NOT NULL REFERENCES posts(post_id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (post_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS follows (
                    follower_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    following_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (follower_id, following_id)
                );

                CREATE TABLE IF NOT EXISTS polls (
                    poll_id TEXT PRIMARY KEY,
                    post_id TEXT NOT NULL UNIQUE REFERENCES posts(post_id) ON DELETE CASCADE,
                    question TEXT NOT NULL,
                    options_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS poll_votes (
                    poll_id TEXT NOT NULL REFERENCES polls(poll_id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    option_index INTEGER NOT NULL,
                    PRIMARY KEY (poll_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS stories (
                    story_id TEXT PRIMARY KEY,
                    author_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    bg_gradient TEXT NOT NULL DEFAULT 'blue',
                    media_filename TEXT DEFAULT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    notif_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    actor_username TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    message TEXT NOT NULL,
                    post_id TEXT DEFAULT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS communities (
                    community_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    slug TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL,
                    department TEXT NOT NULL DEFAULT 'General',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS community_members (
                    community_id TEXT NOT NULL REFERENCES communities(community_id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    PRIMARY KEY (community_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS comments (
                    comment_id TEXT PRIMARY KEY,
                    post_id TEXT NOT NULL REFERENCES posts(post_id) ON DELETE CASCADE,
                    author_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    sender_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    recipient_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    ciphertext_b64 TEXT NOT NULL,
                    nonce_b64 TEXT NOT NULL,
                    aes_key_recipient_b64 TEXT NOT NULL,
                    aes_key_sender_b64 TEXT NOT NULL,
                    signature_b64 TEXT NOT NULL,
                    algorithm TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_pair
                    ON messages(sender_id, recipient_id, created_at ASC);

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    actor_username TEXT NOT NULL,
                    action TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "department" not in cols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN department TEXT NOT NULL DEFAULT 'General'"
                )
            post_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(posts)").fetchall()
            }
            for col_name, col_def in (
                ("media_filename", "TEXT DEFAULT NULL"),
                ("post_type", "TEXT NOT NULL DEFAULT 'text'"),
                ("code_snippet", "TEXT DEFAULT NULL"),
                ("code_lang", "TEXT DEFAULT NULL"),
                ("file_filename", "TEXT DEFAULT NULL"),
                ("file_original_name", "TEXT DEFAULT NULL"),
                ("audience", "TEXT NOT NULL DEFAULT 'lan_only'"),
            ):
                if col_name not in post_cols:
                    conn.execute(
                        f"ALTER TABLE posts ADD COLUMN {col_name} {col_def}"
                    )

    # --- Users ---

    def create_user(self, user: User) -> User:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (
                    user_id, username, display_name, department, bio, role, password_hash,
                    public_key_pem, encrypted_private_key, key_salt, key_nonce, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user.user_id,
                    user.username,
                    user.display_name,
                    user.department,
                    user.bio,
                    user.role.value,
                    user.password_hash,
                    user.public_key_pem,
                    user.encrypted_private_key,
                    user.key_salt,
                    user.key_nonce,
                    user.created_at,
                ),
            )
        return user

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> User:
        return User(
            user_id=row["user_id"],
            username=row["username"],
            display_name=row["display_name"],
            department=row["department"] if "department" in row.keys() else "General",
            bio=row["bio"],
            role=Role(row["role"]),
            password_hash=row["password_hash"],
            public_key_pem=row["public_key_pem"],
            encrypted_private_key=row["encrypted_private_key"],
            key_salt=row["key_salt"],
            key_nonce=row["key_nonce"],
            created_at=row["created_at"],
        )

    def get_user_by_username(self, username: str) -> User | None:
        normalized = username.strip().lower()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ?", (normalized,)
            ).fetchone()
        return self._row_to_user(row) if row else None

    def get_user_by_id(self, user_id: str) -> User | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
        return self._row_to_user(row) if row else None

    def list_users(self) -> list[User]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM users ORDER BY username ASC"
            ).fetchall()
        return [self._row_to_user(r) for r in rows]

    def update_user_profile(self, user: User) -> User:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE users SET display_name = ?, department = ?, bio = ? WHERE user_id = ?",
                (user.display_name, user.department, user.bio, user.user_id),
            )
        return user

    # --- Posts & Comments ---

    def create_post(self, post: Post) -> Post:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO posts (
                    post_id, author_id, content, tags_json, media_filename,
                    post_type, code_snippet, code_lang, file_filename, file_original_name,
                    audience, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post.post_id,
                    post.author_id,
                    post.content,
                    json.dumps(post.tags),
                    post.media_filename,
                    post.post_type,
                    post.code_snippet,
                    post.code_lang,
                    post.file_filename,
                    post.file_original_name,
                    post.audience,
                    post.created_at,
                ),
            )
            if post.poll:
                conn.execute(
                    """
                    INSERT INTO polls (poll_id, post_id, question, options_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        post.poll["poll_id"],
                        post.post_id,
                        post.poll["question"],
                        json.dumps([opt["text"] for opt in post.poll["options"]]),
                    ),
                )
        return post

    def update_post(self, post_id: str, content: str, tags: list[str]) -> Post | None:
        cleaned = content.strip()
        if not cleaned:
            raise ValueError("Post content cannot be empty.")
        normalized_tags = Post._normalize_tags(tags)
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE posts SET content = ?, tags_json = ? WHERE post_id = ?",
                (cleaned, json.dumps(normalized_tags), post_id),
            )
        return self.get_post(post_id)

    def get_post(self, post_id: str) -> Post | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT p.*, u.username AS author_username, u.display_name AS author_display_name
                FROM posts p
                JOIN users u ON u.user_id = p.author_id
                WHERE p.post_id = ?
                """,
                (post_id,),
            ).fetchone()
            if not row:
                return None
            return self._hydrate_post_rows(conn, [row])[0]

    def delete_post(self, post_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM posts WHERE post_id = ?", (post_id,))
            return cur.rowcount > 0

    def fetch_posts_page(self, offset: int, limit: int) -> list[Post]:
        """Fetch a single ordered page of posts with hydrated likes and comments."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, u.username AS author_username, u.display_name AS author_display_name
                FROM posts p
                JOIN users u ON u.user_id = p.author_id
                ORDER BY p.created_at DESC, p.rowid DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
            if not rows:
                return []
            return self._hydrate_post_rows(conn, rows)

    def count_posts(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM posts").fetchone()
        return int(row["cnt"]) if row else 0

    def _hydrate_post_rows(
        self, conn: sqlite3.Connection, rows: list[sqlite3.Row]
    ) -> list[Post]:
        post_ids = [r["post_id"] for r in rows]
        placeholders = ",".join("?" for _ in post_ids)

        likes_map: dict[str, list[str]] = {pid: [] for pid in post_ids}
        like_rows = conn.execute(
            f"SELECT post_id, user_id FROM post_likes WHERE post_id IN ({placeholders})",
            post_ids,
        ).fetchall()
        for lr in like_rows:
            likes_map[lr["post_id"]].append(lr["user_id"])

        reposts_map: dict[str, list[str]] = {pid: [] for pid in post_ids}
        for rr in conn.execute(
            f"SELECT post_id, user_id FROM post_reposts WHERE post_id IN ({placeholders})",
            post_ids,
        ).fetchall():
            reposts_map[rr["post_id"]].append(rr["user_id"])

        bookmarks_map: dict[str, list[str]] = {pid: [] for pid in post_ids}
        for br in conn.execute(
            f"SELECT post_id, user_id FROM post_bookmarks WHERE post_id IN ({placeholders})",
            post_ids,
        ).fetchall():
            bookmarks_map[br["post_id"]].append(br["user_id"])

        polls_map: dict[str, dict[str, object]] = {}
        poll_rows = conn.execute(
            f"SELECT poll_id, post_id, question, options_json FROM polls WHERE post_id IN ({placeholders})",
            post_ids,
        ).fetchall()
        for pr in poll_rows:
            opts = json.loads(pr["options_json"])
            vote_rows = conn.execute(
                "SELECT option_index, user_id FROM poll_votes WHERE poll_id = ?",
                (pr["poll_id"],),
            ).fetchall()
            counts = [0] * len(opts)
            voters: dict[str, int] = {}
            for vr in vote_rows:
                idx = int(vr["option_index"])
                if 0 <= idx < len(opts):
                    counts[idx] += 1
                    voters[vr["user_id"]] = idx
            total_votes = sum(counts)
            polls_map[pr["post_id"]] = {
                "poll_id": pr["poll_id"],
                "question": pr["question"],
                "total_votes": total_votes,
                "voters": voters,
                "options": [
                    {
                        "index": idx,
                        "text": text,
                        "votes": counts[idx],
                        "percentage": round((counts[idx] / total_votes) * 100) if total_votes else 0,
                    }
                    for idx, text in enumerate(opts)
                ],
            }

        comments_map: dict[str, list[Comment]] = {pid: [] for pid in post_ids}
        comment_rows = conn.execute(
            f"""
            SELECT c.*, u.username AS author_username
            FROM comments c
            JOIN users u ON u.user_id = c.author_id
            WHERE c.post_id IN ({placeholders})
            ORDER BY c.created_at ASC, c.rowid ASC
            """,
            post_ids,
        ).fetchall()
        for cr in comment_rows:
            comments_map[cr["post_id"]].append(
                Comment(
                    comment_id=cr["comment_id"],
                    post_id=cr["post_id"],
                    author_id=cr["author_id"],
                    author_username=cr["author_username"],
                    content=cr["content"],
                    created_at=cr["created_at"],
                )
            )

        posts: list[Post] = []
        for r in rows:
            pid = r["post_id"]
            keys = set(r.keys())
            posts.append(
                Post(
                    post_id=pid,
                    author_id=r["author_id"],
                    author_username=r["author_username"],
                    author_display_name=r["author_display_name"],
                    content=r["content"],
                    tags=json.loads(r["tags_json"]),
                    media_filename=r["media_filename"] if "media_filename" in keys else None,
                    post_type=r["post_type"] if "post_type" in keys else "text",
                    code_snippet=r["code_snippet"] if "code_snippet" in keys else None,
                    code_lang=r["code_lang"] if "code_lang" in keys else None,
                    file_filename=r["file_filename"] if "file_filename" in keys else None,
                    file_original_name=r["file_original_name"] if "file_original_name" in keys else None,
                    audience=r["audience"] if "audience" in keys else "lan_only",
                    liked_by=likes_map[pid],
                    reposted_by=reposts_map[pid],
                    bookmarked_by=bookmarks_map[pid],
                    poll=polls_map.get(pid),
                    comments=comments_map[pid],
                    created_at=r["created_at"],
                )
            )
        return posts

    def toggle_like(self, post_id: str, user_id: str) -> tuple[bool, int]:
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM post_likes WHERE post_id = ? AND user_id = ?",
                (post_id, user_id),
            ).fetchone()
            if existing:
                conn.execute(
                    "DELETE FROM post_likes WHERE post_id = ? AND user_id = ?",
                    (post_id, user_id),
                )
                liked = False
            else:
                conn.execute(
                    "INSERT INTO post_likes (post_id, user_id) VALUES (?, ?)",
                    (post_id, user_id),
                )
                liked = True
            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM post_likes WHERE post_id = ?",
                (post_id,),
            ).fetchone()
            return liked, int(count_row["cnt"])

    def add_comment(self, comment: Comment) -> Comment:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO comments (comment_id, post_id, author_id, content, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    comment.comment_id,
                    comment.post_id,
                    comment.author_id,
                    comment.content,
                    comment.created_at,
                ),
            )
        return comment

    def toggle_repost(self, post_id: str, user_id: str) -> tuple[bool, int]:
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM post_reposts WHERE post_id = ? AND user_id = ?",
                (post_id, user_id),
            ).fetchone()
            if existing:
                conn.execute(
                    "DELETE FROM post_reposts WHERE post_id = ? AND user_id = ?",
                    (post_id, user_id),
                )
                reposted = False
            else:
                conn.execute(
                    "INSERT INTO post_reposts (post_id, user_id, created_at) VALUES (?, ?, ?)",
                    (post_id, user_id, utc_now_iso()),
                )
                reposted = True
            cnt = conn.execute(
                "SELECT COUNT(*) AS cnt FROM post_reposts WHERE post_id = ?",
                (post_id,),
            ).fetchone()
            return reposted, int(cnt["cnt"])

    def toggle_bookmark(self, post_id: str, user_id: str) -> tuple[bool, int]:
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM post_bookmarks WHERE post_id = ? AND user_id = ?",
                (post_id, user_id),
            ).fetchone()
            if existing:
                conn.execute(
                    "DELETE FROM post_bookmarks WHERE post_id = ? AND user_id = ?",
                    (post_id, user_id),
                )
                bookmarked = False
            else:
                conn.execute(
                    "INSERT INTO post_bookmarks (post_id, user_id, created_at) VALUES (?, ?, ?)",
                    (post_id, user_id, utc_now_iso()),
                )
                bookmarked = True
            cnt = conn.execute(
                "SELECT COUNT(*) AS cnt FROM post_bookmarks WHERE post_id = ?",
                (post_id,),
            ).fetchone()
            return bookmarked, int(cnt["cnt"])

    def get_bookmarked_posts(self, user_id: str) -> list[Post]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, u.username AS author_username, u.display_name AS author_display_name
                FROM post_bookmarks b
                JOIN posts p ON p.post_id = b.post_id
                JOIN users u ON u.user_id = p.author_id
                WHERE b.user_id = ?
                ORDER BY b.created_at DESC
                """,
                (user_id,),
            ).fetchall()
            if not rows:
                return []
            return self._hydrate_post_rows(conn, rows)

    def toggle_follow(self, follower_id: str, following_id: str) -> bool:
        if follower_id == following_id:
            raise ValueError("Cannot follow yourself.")
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM follows WHERE follower_id = ? AND following_id = ?",
                (follower_id, following_id),
            ).fetchone()
            if existing:
                conn.execute(
                    "DELETE FROM follows WHERE follower_id = ? AND following_id = ?",
                    (follower_id, following_id),
                )
                return False
            conn.execute(
                "INSERT INTO follows (follower_id, following_id, created_at) VALUES (?, ?, ?)",
                (follower_id, following_id, utc_now_iso()),
            )
            return True

    def get_following_ids(self, user_id: str) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT following_id FROM follows WHERE follower_id = ?",
                (user_id,),
            ).fetchall()
        return {r["following_id"] for r in rows}

    def get_follower_counts(self) -> dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT following_id, COUNT(*) AS cnt FROM follows GROUP BY following_id"
            ).fetchall()
        return {r["following_id"]: int(r["cnt"]) for r in rows}

    def vote_poll(self, post_id: str, user_id: str, option_index: int) -> Post | None:
        with self._lock, self._connect() as conn:
            poll = conn.execute(
                "SELECT poll_id, options_json FROM polls WHERE post_id = ?",
                (post_id,),
            ).fetchone()
            if not poll:
                raise LookupError("Poll not found for this post.")
            options = json.loads(poll["options_json"])
            if option_index < 0 or option_index >= len(options):
                raise ValueError("Invalid poll option index.")
            conn.execute(
                """
                INSERT INTO poll_votes (poll_id, user_id, option_index)
                VALUES (?, ?, ?)
                ON CONFLICT(poll_id, user_id) DO UPDATE SET option_index = excluded.option_index
                """,
                (poll["poll_id"], user_id, option_index),
            )
        return self.get_post(post_id)

    # --- Stories ---

    def create_story(
        self,
        author_id: str,
        content: str,
        bg_gradient: str = "blue",
        media_filename: str | None = None,
    ) -> dict[str, object]:
        from app.models.entities import new_id

        cleaned = content.strip()
        if not cleaned and not media_filename:
            raise ValueError("Story content or media is required.")
        story_id = new_id("sty")
        created_at = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO stories (story_id, author_id, content, bg_gradient, media_filename, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (story_id, author_id, cleaned[:280], bg_gradient, media_filename, created_at),
            )
            row = conn.execute(
                """
                SELECT s.*, u.username AS author_username, u.display_name AS author_display_name, u.department
                FROM stories s JOIN users u ON u.user_id = s.author_id WHERE s.story_id = ?
                """,
                (story_id,),
            ).fetchone()
        return dict(row) if row else {}

    def list_stories(self) -> list[dict[str, object]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.*, u.username AS author_username, u.display_name AS author_display_name, u.department
                FROM stories s
                JOIN users u ON u.user_id = s.author_id
                ORDER BY s.created_at DESC, s.rowid DESC
                LIMIT 25
                """
            ).fetchall()
        return [dict(r) for r in rows]

    # --- Notifications ---

    def create_notification(
        self,
        user_id: str,
        actor_username: str,
        kind: str,
        message: str,
        post_id: str | None = None,
    ) -> None:
        from app.models.entities import new_id

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications (notif_id, user_id, actor_username, kind, message, post_id, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (new_id("ntf"), user_id, actor_username, kind, message, post_id, utc_now_iso()),
            )

    def list_notifications(self, user_id: str) -> dict[str, object]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM notifications
                WHERE user_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT 30
                """,
                (user_id,),
            ).fetchall()
        items = [dict(r) for r in rows]
        unread = sum(1 for item in items if not item["is_read"])
        return {"unread_count": unread, "items": items}

    def mark_notifications_read(self, user_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE user_id = ?",
                (user_id,),
            )

    # --- Communities ---

    def list_communities(self, viewer_id: str) -> list[dict[str, object]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*,
                    (SELECT COUNT(*) FROM community_members cm WHERE cm.community_id = c.community_id) AS member_count,
                    EXISTS(SELECT 1 FROM community_members cm2 WHERE cm2.community_id = c.community_id AND cm2.user_id = ?) AS joined_by_viewer
                FROM communities c
                ORDER BY c.name ASC
                """,
                (viewer_id,),
            ).fetchall()
        return [
            {
                "community_id": r["community_id"],
                "name": r["name"],
                "slug": r["slug"],
                "description": r["description"],
                "department": r["department"],
                "member_count": int(r["member_count"]),
                "joined_by_viewer": bool(r["joined_by_viewer"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def toggle_community(self, community_id: str, user_id: str) -> bool:
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM community_members WHERE community_id = ? AND user_id = ?",
                (community_id, user_id),
            ).fetchone()
            if existing:
                conn.execute(
                    "DELETE FROM community_members WHERE community_id = ? AND user_id = ?",
                    (community_id, user_id),
                )
                return False
            conn.execute(
                "INSERT INTO community_members (community_id, user_id) VALUES (?, ?)",
                (community_id, user_id),
            )
            return True

    def get_trending_tags(self, limit: int = 6) -> list[dict[str, object]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT tags_json FROM posts").fetchall()
        counts: dict[str, int] = {}
        for r in rows:
            for tag in json.loads(r["tags_json"]):
                counts[tag] = counts.get(tag, 0) + 1
        sorted_tags = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
        return [{"tag": k, "post_count": v} for k, v in sorted_tags]

    # --- E2EE Messages ---

    def save_message(self, msg: Message) -> Message:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (
                    message_id, sender_id, recipient_id, ciphertext_b64, nonce_b64,
                    aes_key_recipient_b64, aes_key_sender_b64, signature_b64, algorithm, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg.message_id,
                    msg.sender_id,
                    msg.recipient_id,
                    msg.ciphertext_b64,
                    msg.nonce_b64,
                    msg.aes_key_recipient_b64,
                    msg.aes_key_sender_b64,
                    msg.signature_b64,
                    msg.algorithm,
                    msg.created_at,
                ),
            )
        return msg

    def get_thread_messages(self, user_a_id: str, user_b_id: str) -> list[Message]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT m.*,
                       su.username AS sender_username,
                       ru.username AS recipient_username
                FROM messages m
                JOIN users su ON su.user_id = m.sender_id
                JOIN users ru ON ru.user_id = m.recipient_id
                WHERE (m.sender_id = ? AND m.recipient_id = ?)
                   OR (m.sender_id = ? AND m.recipient_id = ?)
                ORDER BY m.created_at ASC, m.rowid ASC
                """,
                (user_a_id, user_b_id, user_b_id, user_a_id),
            ).fetchall()
        return [
            Message(
                message_id=r["message_id"],
                sender_id=r["sender_id"],
                sender_username=r["sender_username"],
                recipient_id=r["recipient_id"],
                recipient_username=r["recipient_username"],
                ciphertext_b64=r["ciphertext_b64"],
                nonce_b64=r["nonce_b64"],
                aes_key_recipient_b64=r["aes_key_recipient_b64"],
                aes_key_sender_b64=r["aes_key_sender_b64"],
                signature_b64=r["signature_b64"],
                algorithm=r["algorithm"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def count_messages(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM messages").fetchone()
        return int(row["cnt"]) if row else 0

    def get_inbox_summary(self, user_id: str) -> list[dict[str, object]]:
        """Return peer conversation summaries ordered by most recent message activity."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    u.user_id,
                    u.username,
                    u.display_name,
                    u.department,
                    u.role,
                    u.public_key_pem,
                    COUNT(m.message_id) AS message_count,
                    SUM(CASE WHEN m.sender_id = u.user_id THEN 1 ELSE 0 END) AS received_count,
                    MAX(m.created_at) AS last_message_at
                FROM users u
                LEFT JOIN messages m
                    ON (m.sender_id = ? AND m.recipient_id = u.user_id)
                    OR (m.sender_id = u.user_id AND m.recipient_id = ?)
                WHERE u.user_id != ?
                GROUP BY u.user_id
                ORDER BY
                    CASE WHEN MAX(m.created_at) IS NULL THEN 1 ELSE 0 END ASC,
                    MAX(m.created_at) DESC,
                    u.username ASC
                """,
                (user_id, user_id, user_id),
            ).fetchall()

        summaries: list[dict[str, object]] = []
        for r in rows:
            peer = User(
                user_id=r["user_id"],
                username=r["username"],
                display_name=r["display_name"],
                department=r["department"] if "department" in r.keys() else "General",
                role=Role(r["role"]),
                password_hash="",
                public_key_pem=r["public_key_pem"],
                encrypted_private_key="",
                key_salt="",
                key_nonce="",
            )
            pub = peer.to_public_dict()
            pub["message_count"] = int(r["message_count"] or 0)
            pub["received_count"] = int(r["received_count"] or 0)
            pub["last_message_at"] = r["last_message_at"]
            summaries.append(pub)
        return summaries

    # --- Audit Logs ---

    def write_audit_log(self, actor_username: str, action: str, detail: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (actor_username, action, detail, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (actor_username, action, detail, utc_now_iso()),
            )

    def get_audit_logs(self, limit: int = 50) -> list[dict[str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT actor_username, action, detail, created_at FROM audit_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "actor": r["actor_username"],
                "action": r["action"],
                "detail": r["detail"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    # --- Seeding ---

    def seed_demo_data_if_empty(self) -> None:
        """Populate initial accounts, posts, stories, communities, and E2EE thread when DB is empty."""
        if not self.list_users():
            self._seed_initial_users_and_posts()
        self.ensure_v2_seed_content()

    def _seed_initial_users_and_posts(self) -> None:
        demo_specs = [
            ("balaji", "Balaji S", "AI Research", Role.MEMBER, "Password123!", "AI engineer building SignBridge gesture recognition and 3D avatar systems."),
            ("techteam", "TechTeam", "Engineering", Role.ADMIN, "Password123!", "Core engineering group maintaining IntraSocial LAN infrastructure."),
            ("arun", "Arunkumar K", "Engineering", Role.MEMBER, "Password123!", "Full-stack developer focused on real-time LAN collaboration tools."),
            ("poornima", "Poornima Dharini", "Product", Role.MEMBER, "Password123!", "Product designer crafting accessible campus and team workflows."),
            ("gokul", "Gokul S", "AI Research", Role.MEMBER, "Password123!", "Machine learning engineer exploring vision models and edge inference."),
            ("ramya", "Ramya", "Operations", Role.MEMBER, "Password123!", "Campus operations coordinator managing internal events and announcements."),
            ("abhinaya", "Abhinaya", "Security", Role.MEMBER, "Password123!", "Security analyst focused on private network hardening and identity."),
            ("alice", "Alice Mercer", "Security", Role.MEMBER, "Password123!", "Security engineer focused on applied cryptography and LAN internal zero-trust messaging."),
            ("bob", "Bob Vance", "Engineering", Role.MODERATOR, "Password123!", "Systems architect building low-latency Python APIs and async internal pipelines."),
            ("admin", "Claire Vance", "Operations", Role.ADMIN, "AdminPass123!", "Platform administrator overseeing LAN access control and security audits."),
        ]

        created_users: dict[str, User] = {}
        for username, display_name, department, role, password, bio in demo_specs:
            bundle = E2EECrypto.generate_user_keypair(password, username)
            user = User(
                username=username,
                display_name=display_name,
                department=department,
                bio=bio,
                role=role,
                password_hash=hash_password(password),
                public_key_pem=bundle.public_key_pem,
                encrypted_private_key=bundle.encrypted_private_key,
                key_salt=bundle.key_salt,
                key_nonce=bundle.key_nonce,
            )
            self.create_user(user)
            created_users[username] = user

        balaji = created_users["balaji"]
        techteam = created_users["techteam"]
        alice = created_users["alice"]
        bob = created_users["bob"]
        admin = created_users["admin"]

        seed_posts = [
            Post(
                author_id=balaji.user_id,
                author_username=balaji.username,
                author_display_name=balaji.display_name,
                content="Completed the SignBridge AI module today! Gesture recognition + 3D avatar working smoothly. #AI #DeepLearning #Project",
                tags=["ai", "deeplearning", "project"],
            ),
            Post(
                author_id=techteam.user_id,
                author_username=techteam.username,
                author_display_name=techteam.display_name,
                content="IntraSocial v2.0 is now live on the LAN! New features: Stories, Team Directory, File Sharing and more. #IntraSocial #ProjectUpdate",
                tags=["intrasocial", "projectupdate"],
            ),
            Post(
                author_id=bob.user_id,
                author_username=bob.username,
                author_display_name=bob.display_name,
                content="Shared the async WebSocket presence router for our LAN node. Latency under 4ms across Wi-Fi clients.",
                tags=["teamelevatex", "projectupdate", "ai"],
                post_type="code",
                code_lang="python",
                code_snippet="async def broadcast_presence(users: set[str]):\n    await asyncio.gather(*(ws.send_json({'online': list(users)}) for ws in clients))",
            ),
            Post(
                author_id=alice.user_id,
                author_username=alice.username,
                author_display_name=alice.display_name,
                content="Quick team poll for Friday's internal LAN engineering demo session:",
                tags=["intrasocial", "teamelevatex"],
                post_type="poll",
                poll={
                    "poll_id": "pol_seed_demo",
                    "question": "Which module should we deep-dive first on Friday?",
                    "options": [
                        {"text": "SignBridge AI Gesture Pipeline"},
                        {"text": "End-to-End Encrypted LAN Messaging"},
                        {"text": "Async Feed Generators & WebSockets"},
                    ],
                },
            ),
            Post(
                author_id=admin.user_id,
                author_username=admin.username,
                author_display_name=admin.display_name,
                content="Role-based access decorators now enforce authentication, ownership checks, and audit logging uniformly across all REST endpoints.",
                tags=["intrasocial", "security"],
            ),
        ]

        for post in reversed(seed_posts):
            self.create_post(post)

        # Follow relationships
        for target in (balaji, techteam, bob, alice):
            if target.user_id != alice.user_id:
                self.toggle_follow(alice.user_id, target.user_id)

        # Sample likes and comment
        self.toggle_like(seed_posts[0].post_id, alice.user_id)
        self.toggle_like(seed_posts[0].post_id, bob.user_id)
        self.toggle_like(seed_posts[1].post_id, alice.user_id)
        self.add_comment(
            Comment(
                post_id=seed_posts[0].post_id,
                author_id=bob.user_id,
                author_username=bob.username,
                content="Impressive frame rate on the 3D avatar pipeline, Balaji.",
            )
        )

        # Seed real E2EE encrypted messages between Alice and Bob
        alice_priv = E2EECrypto.unlock_private_key(
            "Password123!",
            alice.username,
            alice.encrypted_private_key,
            alice.key_salt,
            alice.key_nonce,
        )
        bob_priv = E2EECrypto.unlock_private_key(
            "Password123!",
            bob.username,
            bob.encrypted_private_key,
            bob.key_salt,
            bob.key_nonce,
        )

        env1 = E2EECrypto.encrypt_message(
            "Hi Bob, can you confirm our RSA-OAEP message envelope decrypts cleanly on your session?",
            alice.user_id,
            bob.user_id,
            alice_priv,
            alice.public_key_pem,
            bob.public_key_pem,
        )
        self.save_message(
            Message(
                sender_id=alice.user_id,
                sender_username=alice.username,
                recipient_id=bob.user_id,
                recipient_username=bob.username,
                ciphertext_b64=env1.ciphertext_b64,
                nonce_b64=env1.nonce_b64,
                aes_key_recipient_b64=env1.aes_key_recipient_b64,
                aes_key_sender_b64=env1.aes_key_sender_b64,
                signature_b64=env1.signature_b64,
            )
        )

        env2 = E2EECrypto.encrypt_message(
            "Confirmed, Alice. Both AES-256-GCM decryption and your RSA-PSS signature verified locally.",
            bob.user_id,
            alice.user_id,
            bob_priv,
            bob.public_key_pem,
            alice.public_key_pem,
        )
        self.save_message(
            Message(
                sender_id=bob.user_id,
                sender_username=bob.username,
                recipient_id=alice.user_id,
                recipient_username=alice.username,
                ciphertext_b64=env2.ciphertext_b64,
                nonce_b64=env2.nonce_b64,
                aes_key_recipient_b64=env2.aes_key_recipient_b64,
                aes_key_sender_b64=env2.aes_key_sender_b64,
                signature_b64=env2.signature_b64,
            )
        )
        self.write_audit_log("system", "SEED_INITIALIZED", "Initialized IntraSocial LAN demo data.")

    def ensure_v2_seed_content(self) -> None:
        """Idempotently populate Stories, Communities, and v2 demo colleagues if missing."""
        from app.models.entities import new_id

        with self._connect() as conn:
            has_communities = conn.execute("SELECT 1 FROM communities LIMIT 1").fetchone()
            has_stories = conn.execute("SELECT 1 FROM stories LIMIT 1").fetchone()

        if not has_communities:
            communities = [
                ("AI & Deep Learning Lab", "ai-ml-lab", "SignBridge AI, computer vision, and model benchmarks on the LAN.", "AI Research"),
                ("TechTeam Announcements", "techteam-updates", "Official IntraSocial LAN platform releases and maintenance notes.", "Engineering"),
                ("Team ElevateX", "team-elevatex", "Cross-functional project sprint updates and demo coordination.", "Product"),
                ("Security & Cryptography", "security-crypto", "Zero-trust LAN architecture, E2EE reviews, and RBAC audits.", "Security"),
            ]
            with self._lock, self._connect() as conn:
                for name, slug, desc, dept in communities:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO communities (community_id, name, slug, description, department, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (new_id("com"), name, slug, desc, dept, utc_now_iso()),
                    )

        if not has_stories:
            story_specs = [
                ("arun", "Building real-time LAN WebSocket sync for IntraSocial v2.0", "blue"),
                ("poornima", "Finalized clean 3-column dashboard spacing and typography.", "indigo"),
                ("gokul", "Running local vision model inference benchmarks on edge GPU.", "teal"),
                ("ramya", "Friday campus tech showcase schedule is now pinned!", "purple"),
                ("abhinaya", "All LAN E2EE RSA-2048 keys verified healthy.", "slate"),
                ("techteam", "IntraSocial v2.0 is live on the private LAN!", "sky"),
            ]
            for uname, text, grad in story_specs:
                u = self.get_user_by_username(uname)
                if u:
                    self.create_story(u.user_id, text, bg_gradient=grad)

