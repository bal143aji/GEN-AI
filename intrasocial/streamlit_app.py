"""IntraSocial: Professional Instagram-inspired LAN social media and E2EE messaging UI."""

from __future__ import annotations

import asyncio
import base64
import html
import os
import threading
import time
from datetime import datetime
from typing import Any

import httpx
import streamlit as st
import uvicorn

from app.api.server import app as fastapi_app
from app.config import get_lan_ip, settings
from app.security.crypto import E2EECrypto
from app.services.async_client import fetch_dashboard_bundle

API_BASE_URL = os.environ.get("INTRASOCIAL_API_URL", settings.api_base_url)
DEPARTMENTS = ["General", "Engineering", "Security", "Operations", "Product", "Research"]
AVATAR_PALETTE = [
    "#1E3A8A",
    "#0F766E",
    "#334155",
    "#4338CA",
    "#0369A1",
    "#1D4ED8",
    "#047857",
]

SVG_SHIELD = (
    "<svg width='13' height='13' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
    "stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;margin-right:4px;'>"
    "<path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/></svg>"
)
SVG_GRID = (
    "<svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
    "stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;margin-right:5px;'>"
    "<rect x='3' y='3' width='7' height='7'/><rect x='14' y='3' width='7' height='7'/>"
    "<rect x='14' y='14' width='7' height='7'/><rect x='3' y='14' width='7' height='7'/></svg>"
)
SVG_SEND = (
    "<svg width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
    "stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;margin-right:5px;'>"
    "<line x1='22' y1='2' x2='11' y2='13'/><polygon points='22 2 15 22 11 13 2 9 22 2'/></svg>"
)


@st.cache_resource
def ensure_backend_running(base_url: str) -> str:
    """Start the embedded FastAPI server on 0.0.0.0 in a daemon thread if not already listening."""
    try:
        resp = httpx.get(f"{base_url}/api/health", timeout=1.0)
        if resp.status_code == 200:
            return base_url
    except Exception:
        pass

    config = uvicorn.Config(
        fastapi_app,
        host=settings.api_host,
        port=settings.api_port,
        log_level="warning",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True, name="intrasocial-api")
    thread.start()

    for _ in range(50):
        try:
            resp = httpx.get(f"{base_url}/api/health", timeout=0.5)
            if resp.status_code == 200:
                return base_url
        except Exception:
            time.sleep(0.1)
    return base_url


@st.cache_data(ttl=300, show_spinner=False)
def fetch_media_bytes(filename: str) -> bytes | None:
    """Fetch sanitized post media bytes from local API so LAN mobile clients load via port 8501."""
    if not filename:
        return None
    try:
        with httpx.Client(base_url=API_BASE_URL, timeout=5.0) as client:
            resp = client.get(f"/api/media/{filename}")
            if resp.status_code == 200:
                return resp.content
    except Exception:
        return None
    return None


def inject_instagram_styles() -> None:
    """Apply crisp, Instagram-inspired light-theme professional web styling (zero emojis)."""
    st.markdown(
        """
        <style>
        html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
            background-color: #FAFAFA !important;
            color: #0F172A !important;
        }
        #MainMenu, footer {
            visibility: hidden;
        }
        .block-container {
            max-width: 610px;
            padding-top: 0.9rem;
            padding-bottom: 3rem;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF !important;
            border: 1px solid #DBDBDB !important;
            border-radius: 14px !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        input, textarea, [data-baseweb="select"] > div {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border-color: #CBD5E1 !important;
        }
        [data-testid="stExpander"] {
            background-color: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 10px !important;
        }
        [data-testid="stExpander"] summary, [data-testid="stExpander"] p {
            color: #0F172A !important;
        }
        .ig-brand {
            font-size: 1.48rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: #0F172A;
            line-height: 1.15;
        }
        .ig-brand-sub {
            font-size: 0.78rem;
            color: #64748B;
            margin-top: 0.15rem;
        }
        .ig-pill {
            display: inline-block;
            font-size: 0.7rem;
            font-weight: 600;
            padding: 0.16rem 0.52rem;
            border-radius: 999px;
            background-color: #F1F5F9;
            color: #334155;
            border: 1px solid #E2E8F0;
            margin-right: 0.3rem;
            margin-bottom: 0.2rem;
        }
        .ig-pill-accent {
            background-color: #EFF6FF;
            color: #1D4ED8;
            border: 1px solid #BFDBFE;
        }
        .ig-pill-ok {
            background-color: #ECFDF5;
            color: #065F46;
            border: 1px solid #A7F3D0;
        }
        .ig-stories {
            display: flex;
            flex-direction: row;
            gap: 14px;
            overflow-x: auto;
            padding: 6px 2px 4px 2px;
            scrollbar-width: thin;
        }
        .ig-story-item {
            display: flex;
            flex-direction: column;
            align-items: center;
            min-width: 68px;
            text-align: center;
        }
        .ig-story-ring {
            width: 58px;
            height: 58px;
            border-radius: 50%;
            padding: 2.5px;
            background: linear-gradient(135deg, #0F172A 0%, #2563EB 55%, #0EA5E9 100%);
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .ig-story-inner {
            width: 100%;
            height: 100%;
            border-radius: 50%;
            border: 2.5px solid #FFFFFF;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.92rem;
            letter-spacing: 0.02em;
        }
        .ig-story-name {
            font-size: 0.73rem;
            font-weight: 600;
            color: #0F172A;
            margin-top: 5px;
            max-width: 70px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }
        .ig-story-dept {
            font-size: 0.64rem;
            color: #64748B;
            max-width: 70px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }
        .ig-avatar {
            width: 38px;
            height: 38px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.82rem;
            flex-shrink: 0;
        }
        .ig-avatar-lg {
            width: 74px;
            height: 74px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: #FFFFFF;
            font-weight: 700;
            font-size: 1.5rem;
            border: 3px solid #E2E8F0;
            flex-shrink: 0;
        }
        .ig-post-head {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 0.35rem;
        }
        .ig-post-author {
            font-size: 0.92rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.2;
        }
        .ig-post-meta {
            font-size: 0.74rem;
            color: #64748B;
        }
        .ig-text-card {
            background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%);
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.85rem 0.95rem;
            margin: 0.35rem 0 0.55rem 0;
            font-size: 0.94rem;
            line-height: 1.55;
            color: #0F172A;
        }
        .ig-comment-preview {
            font-size: 0.83rem;
            color: #334155;
            margin-top: 0.35rem;
            padding: 0.35rem 0.6rem;
            background-color: #F8FAFC;
            border-left: 2px solid #CBD5E1;
            border-radius: 0 6px 6px 0;
        }
        .ig-bubble-wrap {
            display: flex;
            margin-bottom: 0.55rem;
        }
        .ig-bubble-self {
            justify-content: flex-end;
        }
        .ig-bubble-peer {
            justify-content: flex-start;
        }
        .ig-bubble {
            max-width: 82%;
            padding: 0.65rem 0.92rem;
            border-radius: 18px;
            font-size: 0.9rem;
            line-height: 1.42;
            word-wrap: break-word;
        }
        .ig-bubble-self .ig-bubble {
            background-color: #2563EB;
            color: #FFFFFF;
            border-bottom-right-radius: 4px;
        }
        .ig-bubble-peer .ig-bubble {
            background-color: #F1F5F9;
            color: #0F172A;
            border: 1px solid #E2E8F0;
            border-bottom-left-radius: 4px;
        }
        .ig-bubble-meta {
            font-size: 0.68rem;
            opacity: 0.8;
            margin-top: 0.28rem;
        }
        .ig-stat-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 8px;
            margin-top: 0.8rem;
            padding-top: 0.75rem;
            border-top: 1px solid #E2E8F0;
            text-align: center;
        }
        .ig-stat-val {
            font-size: 1.08rem;
            font-weight: 700;
            color: #0F172A;
        }
        .ig-stat-lbl {
            font-size: 0.72rem;
            color: #64748B;
        }
        .ig-grid-tile {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.65rem;
            min-height: 115px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .ig-grid-text {
            font-size: 0.78rem;
            color: #1E293B;
            line-height: 1.38;
        }
        .ig-grid-meta {
            font-size: 0.69rem;
            color: #64748B;
            margin-top: 0.45rem;
            font-weight: 600;
        }
        div[role="radiogroup"] {
            background: #FFFFFF;
            border: 1px solid #DBDBDB;
            border-radius: 12px;
            padding: 0.35rem 0.55rem;
            justify-content: space-between;
        }
        div[role="radiogroup"] label, div[role="radiogroup"] span, div[role="radiogroup"] p {
            color: #0F172A !important;
            font-weight: 600 !important;
        }
        .stButton > button,
        div[data-testid="stFormSubmitButton"] > button {
            border-radius: 8px !important;
            font-weight: 600 !important;
            transition: background-color 0.15s ease, border-color 0.15s ease;
        }
        .stButton > button[kind="secondary"],
        div[data-testid="stFormSubmitButton"] > button[kind="secondary"] {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            border: 1px solid #CBD5E1 !important;
        }
        .stButton > button[kind="secondary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[kind="secondary"]:hover {
            background-color: #F1F5F9 !important;
            border-color: #94A3B8 !important;
            color: #0F172A !important;
        }
        .stButton > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
            background-color: #2563EB !important;
            color: #FFFFFF !important;
            border: 1px solid #2563EB !important;
        }
        .stButton > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
            background-color: #1D4ED8 !important;
            border-color: #1D4ED8 !important;
            color: #FFFFFF !important;
        }
        .stButton > button p,
        div[data-testid="stFormSubmitButton"] > button p {
            color: inherit !important;
        }
        @media (max-width: 640px) {
            .block-container {
                padding-left: 0.55rem !important;
                padding-right: 0.55rem !important;
                padding-top: 0.65rem !important;
            }
            .ig-brand {
                font-size: 1.28rem;
            }
            .ig-bubble {
                max-width: 90%;
            }
            div[data-testid="stHorizontalBlock"] {
                gap: 0.45rem !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_initials(display_name: str, username: str) -> str:
    parts = [p for p in display_name.strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    if parts:
        return parts[0][:2].upper()
    return username[:2].upper()


def get_avatar_color(username: str) -> str:
    idx = sum(ord(c) for c in username) % len(AVATAR_PALETTE)
    return AVATAR_PALETTE[idx]


def format_timestamp(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%b %d, %H:%M")
    except Exception:
        return iso_str


def api_request(
    method: str,
    path: str,
    token: str | None = None,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> tuple[bool, Any]:
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with httpx.Client(base_url=API_BASE_URL, timeout=10.0) as client:
            resp = client.request(
                method, path, headers=headers, json=json_body, params=params
            )
        if resp.status_code >= 400:
            detail = "Request failed."
            try:
                detail = resp.json().get("detail", detail)
            except Exception:
                pass
            return False, detail
        return True, resp.json()
    except Exception as exc:
        return False, f"Network error: {exc}"


def init_session_state() -> None:
    defaults: dict[str, Any] = {
        "token": None,
        "user": None,
        "private_key": None,
        "users_directory": [],
        "feed_posts": [],
        "feed_cursor": 0,
        "feed_has_more": False,
        "feed_total": 0,
        "feed_tag": "",
        "feed_query": "",
        "briefing_data": None,
        "lan_info": None,
        "nav_section": "Feed",
        "_pending_nav": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def complete_authentication(auth_payload: dict[str, Any], password: str) -> None:
    """Store JWT and unlock the user's RSA private key locally in session memory."""
    user = auth_payload["user"]
    key_bundle = auth_payload["key_bundle"]
    private_key = E2EECrypto.unlock_private_key(
        password=password,
        username=user["username"],
        encrypted_private_key_b64=key_bundle["encrypted_private_key"],
        key_salt_b64=key_bundle["key_salt"],
        key_nonce_b64=key_bundle["key_nonce"],
    )

    st.session_state["token"] = auth_payload["access_token"]
    st.session_state["user"] = user
    st.session_state["private_key"] = private_key

    bundle = asyncio.run(
        fetch_dashboard_bundle(
            api_base_url=API_BASE_URL,
            token=auth_payload["access_token"],
            batch_size=settings.default_feed_batch_size,
        )
    )
    st.session_state["user"] = bundle["me"]
    st.session_state["users_directory"] = bundle["users"]
    st.session_state["lan_info"] = bundle["lan_info"]
    feed = bundle["feed"]
    st.session_state["feed_posts"] = feed["posts"]
    st.session_state["feed_cursor"] = feed["next_offset"]
    st.session_state["feed_has_more"] = feed["has_more"]
    st.session_state["feed_total"] = feed["total_posts"]


def sign_out() -> None:
    st.session_state["token"] = None
    st.session_state["user"] = None
    st.session_state["private_key"] = None
    st.session_state["briefing_data"] = None
    st.session_state["lan_info"] = None
    st.session_state["users_directory"] = []
    st.session_state["feed_posts"] = []
    st.session_state["feed_cursor"] = 0
    st.session_state["feed_total"] = 0
    st.session_state["feed_has_more"] = False
    st.session_state["feed_tag"] = ""
    st.session_state["feed_query"] = ""
    st.session_state["_pending_nav"] = "Feed"
    st.session_state.pop("selected_peer_username", None)


def reload_feed(reset: bool = True) -> None:
    token = st.session_state["token"]
    cursor = 0 if reset else st.session_state["feed_cursor"]
    params: dict[str, Any] = {
        "cursor": cursor,
        "batch_size": settings.default_feed_batch_size,
    }
    if st.session_state["feed_tag"]:
        params["tag"] = st.session_state["feed_tag"]
    if st.session_state["feed_query"]:
        params["q"] = st.session_state["feed_query"]

    ok, data = api_request("GET", "/api/posts/feed", token=token, params=params)
    if not ok:
        st.error(str(data))
        return

    if reset:
        st.session_state["feed_posts"] = data["posts"]
    else:
        existing_ids = {p["post_id"] for p in st.session_state["feed_posts"]}
        for post in data["posts"]:
            if post["post_id"] not in existing_ids:
                st.session_state["feed_posts"].append(post)
    st.session_state["feed_cursor"] = data["next_offset"]
    st.session_state["feed_has_more"] = data["has_more"]
    st.session_state["feed_total"] = data["total_posts"]


def render_auth_view() -> None:
    lan_ip = get_lan_ip()
    with st.container(border=True):
        st.markdown(
            f"""
            <div style="text-align: center; padding: 0.75rem 0 0.5rem 0;">
                <div class="ig-brand" style="font-size: 1.95rem;">IntraSocial</div>
                <div class="ig-brand-sub">
                    Internal LAN Social Network and End-to-End Encrypted Direct Messaging
                </div>
                <div style="margin-top: 0.55rem;">
                    <span class="ig-pill ig-pill-accent">LAN URL: http://{html.escape(lan_ip)}:{settings.web_port}</span>
                    <span class="ig-pill ig-pill-ok">{SVG_SHIELD}RSA-2048 + AES-256-GCM</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    tab_login, tab_register = st.tabs(["Sign In", "Sign Up"])

    with tab_login:
        with st.container(border=True):
            with st.form("login_form"):
                username = st.text_input("Username", placeholder="alice")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Log In", use_container_width=True, type="primary")
            if submitted:
                if not username.strip() or not password:
                    st.error("Please enter both username and password.")
                else:
                    ok, data = api_request(
                        "POST",
                        "/api/auth/login",
                        json_body={"username": username.strip(), "password": password},
                    )
                    if ok:
                        complete_authentication(data, password)
                        st.rerun()
                    else:
                        st.error(str(data))

        with st.expander("Quick Demo Accounts"):
            st.caption("Evaluate Member, Moderator, and Admin roles with one click.")
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("Alice (Member)", use_container_width=True):
                    ok, data = api_request(
                        "POST",
                        "/api/auth/login",
                        json_body={"username": "alice", "password": "Password123!"},
                    )
                    if ok:
                        complete_authentication(data, "Password123!")
                        st.rerun()
            with c2:
                if st.button("Bob (Moderator)", use_container_width=True):
                    ok, data = api_request(
                        "POST",
                        "/api/auth/login",
                        json_body={"username": "bob", "password": "Password123!"},
                    )
                    if ok:
                        complete_authentication(data, "Password123!")
                        st.rerun()
            with c3:
                if st.button("Claire (Admin)", use_container_width=True):
                    ok, data = api_request(
                        "POST",
                        "/api/auth/login",
                        json_body={"username": "admin", "password": "AdminPass123!"},
                    )
                    if ok:
                        complete_authentication(data, "AdminPass123!")
                        st.rerun()

    with tab_register:
        with st.container(border=True):
            st.subheader("Create Internal Account")
            st.caption("Generates an RSA-2048 keypair protected by your password.")
            with st.form("register_form"):
                reg_username = st.text_input(
                    "Username", placeholder="letters, numbers, underscores (3-24 chars)"
                )
                reg_display = st.text_input("Full Name", placeholder="Jordan Lee")
                reg_dept = st.selectbox("Department", options=DEPARTMENTS)
                reg_bio = st.text_area("Bio (optional)", max_chars=280, height=70)
                reg_password = st.text_input(
                    "Password (minimum 8 characters)", type="password"
                )
                reg_confirm = st.text_input("Confirm Password", type="password")
                reg_submit = st.form_submit_button(
                    "Sign Up", use_container_width=True, type="primary"
                )
            if reg_submit:
                if reg_password != reg_confirm:
                    st.error("Passwords do not match.")
                elif len(reg_password) < 8:
                    st.error("Password must be at least 8 characters long.")
                else:
                    ok, data = api_request(
                        "POST",
                        "/api/auth/register",
                        json_body={
                            "username": reg_username.strip(),
                            "display_name": reg_display.strip() or reg_username.strip(),
                            "department": reg_dept,
                            "password": reg_password,
                            "bio": reg_bio.strip(),
                        },
                    )
                    if ok:
                        complete_authentication(data, reg_password)
                        st.rerun()
                    else:
                        st.error(str(data))


def render_stories_tray(token: str) -> None:
    """Instagram Stories-style horizontal tray of active LAN colleagues."""
    ok, dir_data = api_request("GET", "/api/users", token=token)
    if ok:
        st.session_state["users_directory"] = dir_data
    members: list[dict[str, Any]] = st.session_state.get("users_directory", [])
    if not members:
        return

    story_cards: list[str] = []
    for member in members:
        initials = html.escape(get_initials(member["display_name"], member["username"]))
        color = get_avatar_color(member["username"])
        uname = html.escape(member["username"])
        dept = html.escape(member.get("department", "General"))
        story_cards.append(
            f"<div class='ig-story-item'>"
            f"<div class='ig-story-ring'>"
            f"<div class='ig-story-inner' style='background-color: {color};'>{initials}</div>"
            f"</div>"
            f"<div class='ig-story-name'>@{uname}</div>"
            f"<div class='ig-story-dept'>{dept}</div>"
            f"</div>"
        )

    with st.container(border=True):
        st.markdown(
            f"<div class='ig-post-meta' style='margin-bottom: 4px; font-weight: 700;'>"
            f"LAN Team Directory ({len(members)} active)</div>"
            f"<div class='ig-stories'>{''.join(story_cards)}</div>",
            unsafe_allow_html=True,
        )


def render_post_card(post: dict[str, Any], user: dict[str, Any], token: str) -> None:
    """Render an Instagram-style Post object with media/text, action bar, and comments."""
    with st.container(border=True):
        initials = html.escape(
            get_initials(post["author_display_name"], post["author_username"])
        )
        avatar_color = get_avatar_color(post["author_username"])
        can_delete = (
            post["author_id"] == user["user_id"]
            or user["role"] in ("moderator", "admin")
        )

        h_left, h_right = st.columns([5, 1.3])
        with h_left:
            st.markdown(
                f"<div class='ig-post-head'>"
                f"<div class='ig-avatar' style='background-color: {avatar_color};'>{initials}</div>"
                f"<div>"
                f"<div class='ig-post-author'>{html.escape(post['author_display_name'])} "
                f"<span class='ig-post-meta'>@{html.escape(post['author_username'])}</span></div>"
                f"<div class='ig-post-meta'>{html.escape(format_timestamp(post['created_at']))}</div>"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with h_right:
            if can_delete and st.button(
                "Delete",
                key=f"del_{post['post_id']}",
                use_container_width=True,
            ):
                ok, res = api_request(
                    "DELETE", f"/api/posts/{post['post_id']}", token=token
                )
                if ok:
                    reload_feed(reset=True)
                    st.rerun()
                else:
                    st.error(str(res))

        media_file = post.get("media_filename")
        if media_file:
            img_bytes = fetch_media_bytes(media_file)
            if img_bytes:
                st.image(img_bytes, use_container_width=True)
            st.markdown(
                f"<div style='font-size: 0.94rem; line-height: 1.5; color: #0F172A; margin: 0.45rem 0;'>"
                f"<strong style='margin-right: 0.35rem;'>@{html.escape(post['author_username'])}</strong>"
                f"{html.escape(post['content'])}"
                f"</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<div class='ig-text-card'>"
                f"<strong style='margin-right: 0.35rem;'>@{html.escape(post['author_username'])}</strong>"
                f"{html.escape(post['content'])}"
                f"</div>",
                unsafe_allow_html=True,
            )

        if post["tags"]:
            badges = " ".join(
                f"<span class='ig-pill'>#{html.escape(tag)}</span>"
                for tag in post["tags"]
            )
            st.markdown(badges, unsafe_allow_html=True)

        act_like, act_msg, _ = st.columns([1.25, 1.35, 2.4])
        with act_like:
            like_label = (
                f"Liked ({post['like_count']})"
                if post["liked_by_viewer"]
                else f"Like ({post['like_count']})"
            )
            if st.button(
                like_label,
                key=f"like_{post['post_id']}",
                use_container_width=True,
            ):
                ok, res = api_request(
                    "POST", f"/api/posts/{post['post_id']}/like", token=token
                )
                if ok:
                    post["liked_by_viewer"] = res["liked"]
                    post["like_count"] = res["like_count"]
                    st.rerun()
                else:
                    st.error(str(res))
        with act_msg:
            if post["author_username"] != user["username"] and st.button(
                "Message",
                key=f"msg_{post['post_id']}",
                use_container_width=True,
            ):
                st.session_state["selected_peer_username"] = post["author_username"]
                st.session_state["_pending_nav"] = "Messages"
                st.rerun()

        if post["comments"]:
            latest_cmt = post["comments"][-1]
            st.markdown(
                f"<div class='ig-comment-preview'>"
                f"<strong>@{html.escape(latest_cmt['author_username'])}</strong> "
                f"{html.escape(latest_cmt['content'])}"
                f"</div>",
                unsafe_allow_html=True,
            )

        with st.expander(f"Comments ({post['comment_count']})"):
            if not post["comments"]:
                st.caption("No comments yet. Start the conversation.")
            else:
                for cmt in post["comments"]:
                    st.markdown(
                        f"**@{html.escape(cmt['author_username'])}** "
                        f"<span class='ig-post-meta'>{html.escape(format_timestamp(cmt['created_at']))}</span>",
                        unsafe_allow_html=True,
                    )
                    st.write(cmt["content"])
            with st.form(f"cmt_form_{post['post_id']}", clear_on_submit=True):
                cmt_text = st.text_input(
                    "Add a comment",
                    max_chars=500,
                    label_visibility="collapsed",
                    placeholder="Add a comment...",
                )
                cmt_submit = st.form_submit_button("Post Comment", use_container_width=True)
            if cmt_submit:
                if not cmt_text.strip():
                    st.error("Comment cannot be empty.")
                else:
                    ok, res = api_request(
                        "POST",
                        f"/api/posts/{post['post_id']}/comments",
                        token=token,
                        json_body={"content": cmt_text},
                    )
                    if ok:
                        reload_feed(reset=True)
                        st.rerun()
                    else:
                        st.error(str(res))


def render_feed_section(user: dict[str, Any], token: str) -> None:
    render_stories_tray(token)

    with st.expander("Search and Filter Feed", expanded=False):
        col_q, col_t = st.columns([2, 1])
        with col_q:
            q_input = st.text_input(
                "Search",
                value=st.session_state["feed_query"],
                placeholder="Search posts or colleagues...",
            )
        with col_t:
            t_input = st.text_input(
                "Tag",
                value=st.session_state["feed_tag"],
                placeholder="engineering",
            )
        btn_apply, btn_reset = st.columns(2)
        with btn_apply:
            if st.button("Apply Filter", use_container_width=True, type="primary"):
                st.session_state["feed_query"] = q_input.strip()
                st.session_state["feed_tag"] = t_input.strip().lower()
                reload_feed(reset=True)
                st.rerun()
        with btn_reset:
            if st.button("Reset Filter", use_container_width=True):
                st.session_state["feed_query"] = ""
                st.session_state["feed_tag"] = ""
                reload_feed(reset=True)
                st.rerun()

    posts: list[dict[str, Any]] = st.session_state["feed_posts"]
    if st.session_state["feed_tag"] or st.session_state["feed_query"]:
        st.caption(
            f"Filtered results: {len(posts)} loaded | tag='{st.session_state['feed_tag']}' query='{st.session_state['feed_query']}'"
        )

    if not posts:
        st.info("No posts match the current filter.")
        return

    for post in posts:
        render_post_card(post, user, token)

    if st.session_state["feed_has_more"]:
        if st.button("Load More Posts", use_container_width=True, type="primary"):
            reload_feed(reset=False)
            st.rerun()
    else:
        st.caption(
            f"You are caught up ({len(posts)} of {st.session_state['feed_total']} posts loaded via generator stream)."
        )


def render_create_section(token: str) -> None:
    with st.container(border=True):
        st.subheader("Create New Post")
        st.caption("Share a photo or status update with your LAN team.")
        with st.form("create_post_form", clear_on_submit=True):
            uploaded_file = st.file_uploader(
                "Attach Photo (optional, PNG/JPG/WEBP up to 4 MB)",
                type=["png", "jpg", "jpeg", "webp"],
            )
            content = st.text_area(
                "Caption",
                placeholder="Write a caption or update...",
                max_chars=2000,
                height=120,
            )
            raw_tags = st.text_input(
                "Tags (comma-separated, up to 5)",
                placeholder="announcements, engineering, security, ops",
            )
            submitted = st.form_submit_button(
                "Share Post", use_container_width=True, type="primary"
            )
        if submitted:
            if not content.strip():
                st.error("Caption cannot be empty.")
            else:
                image_b64: str | None = None
                if uploaded_file is not None:
                    raw_bytes = uploaded_file.getvalue()
                    if len(raw_bytes) > 4 * 1024 * 1024:
                        st.error("Image exceeds 4 MB limit.")
                        return
                    image_b64 = base64.b64encode(raw_bytes).decode("ascii")

                tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
                payload: dict[str, Any] = {"content": content, "tags": tags}
                if image_b64:
                    payload["image_b64"] = image_b64

                ok, res = api_request("POST", "/api/posts", token=token, json_body=payload)
                if ok:
                    reload_feed(reset=True)
                    st.session_state["_pending_nav"] = "Feed"
                    st.rerun()
                else:
                    st.error(str(res))


def _render_thread_fragment(
    user: dict[str, Any],
    peer: dict[str, Any],
    token: str,
    private_key: Any,
) -> None:
    """Render and auto-refresh decrypted Instagram Direct style E2EE message bubbles."""
    ok, thread_data = api_request(
        "GET", f"/api/messages/thread/{peer['username']}", token=token
    )
    if not ok:
        st.error(str(thread_data))
        return

    envelopes: list[dict[str, Any]] = thread_data["messages"]
    if not envelopes:
        st.info(
            f"No encrypted messages with {peer['display_name']} yet. Send the first message below."
        )
        return

    bubble_html: list[str] = []
    for env in envelopes:
        sender_pub = (
            user["public_key_pem"]
            if env["sender_id"] == user["user_id"]
            else peer["public_key_pem"]
        )
        try:
            decrypted = E2EECrypto.decrypt_message(
                envelope=env,
                viewer_id=user["user_id"],
                viewer_private_key=private_key,
                sender_public_key_pem=sender_pub,
            )
            sig_status = "Verified" if decrypted.signature_verified else "Unverified"
            plaintext = decrypted.plaintext
        except Exception as exc:
            sig_status = "Decryption Error"
            plaintext = f"[Unable to decrypt message: {exc}]"

        is_self = env["sender_id"] == user["user_id"]
        wrap_cls = "ig-bubble-self" if is_self else "ig-bubble-peer"
        ts = html.escape(format_timestamp(env["created_at"]))
        safe_text = html.escape(plaintext).replace("\n", "<br>")
        bubble_html.append(
            f"<div class='ig-bubble-wrap {wrap_cls}'>"
            f"<div class='ig-bubble'>"
            f"{safe_text}"
            f"<div class='ig-bubble-meta'>{ts} | {html.escape(sig_status)}</div>"
            f"</div>"
            f"</div>"
        )

    with st.container(border=True):
        st.markdown("".join(bubble_html), unsafe_allow_html=True)

    with st.expander("Encryption Inspector (Latest Envelope)"):
        latest = envelopes[-1]
        st.caption(
            "Exact encrypted envelope transmitted over the LAN REST API and stored in SQLite. Plaintext never leaves the client."
        )
        st.json(
            {
                "message_id": latest["message_id"],
                "algorithm": latest["algorithm"],
                "nonce_b64": latest["nonce_b64"],
                "ciphertext_b64": latest["ciphertext_b64"][:64] + "...",
                "aes_key_recipient_b64": latest["aes_key_recipient_b64"][:48] + "...",
                "signature_b64": latest["signature_b64"][:48] + "...",
            }
        )


def render_messages_section(user: dict[str, Any], token: str) -> None:
    private_key = st.session_state.get("private_key")
    if private_key is None:
        st.error("Session private key is locked. Please sign in again.")
        return

    ok, inbox_data = api_request("GET", "/api/messages/inbox", token=token)
    if ok:
        peers = inbox_data
    else:
        ok_dir, dir_data = api_request("GET", "/api/users", token=token)
        if ok_dir:
            st.session_state["users_directory"] = dir_data
        peers = [
            {**u, "message_count": 0, "received_count": 0}
            for u in st.session_state["users_directory"]
            if u["username"] != user["username"]
        ]

    if not peers:
        st.info("No other LAN members available for messaging yet.")
        return

    peer_by_username = {p["username"]: p for p in peers}

    with st.container(border=True):
        st.markdown(
            f"<div class='ig-post-author' style='margin-bottom: 0.4rem;'>{SVG_SEND}Direct Messages</div>",
            unsafe_allow_html=True,
        )
        active_peers = [p for p in peers if p.get("message_count", 0) > 0]
        if active_peers:
            st.caption("Active Conversations")
            quick_cols = st.columns(min(len(active_peers), 3))
            for idx, ap in enumerate(active_peers[:3]):
                with quick_cols[idx]:
                    if st.button(
                        f"@{ap['username']} ({ap['message_count']})",
                        key=f"inbox_quick_{ap['username']}",
                        use_container_width=True,
                    ):
                        st.session_state["selected_peer_username"] = ap["username"]

        col_sel, col_ref = st.columns([3.5, 1])
        with col_sel:
            selected_username = st.selectbox(
                "Conversation",
                options=[p["username"] for p in peers],
                key="selected_peer_username",
                format_func=lambda uname: (
                    f"{peer_by_username[uname]['display_name']} (@{uname}) - "
                    f"{peer_by_username[uname].get('department', 'General')} "
                    f"({peer_by_username[uname].get('message_count', 0)} msgs)"
                ),
            )
        with col_ref:
            st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
            if st.button("Refresh", key="refresh_thread_btn", use_container_width=True):
                st.rerun()

        peer = peer_by_username[selected_username]
        peer_initials = html.escape(get_initials(peer["display_name"], peer["username"]))
        peer_color = get_avatar_color(peer["username"])
        st.markdown(
            f"<div class='ig-post-head' style='margin-top: 0.35rem;'>"
            f"<div class='ig-avatar' style='background-color: {peer_color};'>{peer_initials}</div>"
            f"<div>"
            f"<div class='ig-post-author'>{html.escape(peer['display_name'])} "
            f"<span class='ig-pill ig-pill-ok'>{SVG_SHIELD}E2EE Verified</span></div>"
            f"<div class='ig-post-meta'>@{html.escape(peer['username'])} | Key: {html.escape(peer['key_fingerprint'])}</div>"
            f"</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    live_thread = st.fragment(run_every=4)(_render_thread_fragment)
    live_thread(user=user, peer=peer, token=token, private_key=private_key)

    prompt_text = st.chat_input(
        f"Message @{peer['username']} (end-to-end encrypted)...",
        max_chars=2000,
    )
    if prompt_text:
        if not prompt_text.strip():
            st.error("Message cannot be empty.")
        else:
            envelope = E2EECrypto.encrypt_message(
                plaintext=prompt_text.strip(),
                sender_id=user["user_id"],
                recipient_id=peer["user_id"],
                sender_private_key=private_key,
                sender_public_key_pem=user["public_key_pem"],
                recipient_public_key_pem=peer["public_key_pem"],
            )
            ok, res = api_request(
                "POST",
                "/api/messages",
                token=token,
                json_body={
                    "recipient_username": peer["username"],
                    "ciphertext_b64": envelope.ciphertext_b64,
                    "nonce_b64": envelope.nonce_b64,
                    "aes_key_recipient_b64": envelope.aes_key_recipient_b64,
                    "aes_key_sender_b64": envelope.aes_key_sender_b64,
                    "signature_b64": envelope.signature_b64,
                    "algorithm": envelope.algorithm,
                },
            )
            if ok:
                st.rerun()
            else:
                st.error(str(res))


def render_briefing_section(token: str) -> None:
    with st.container(border=True):
        col_title, col_btn = st.columns([3, 1])
        with col_title:
            st.subheader("Network Briefing")
            st.caption(
                "Concurrent Async I/O telemetry combining LAN metrics and external REST APIs."
            )
        with col_btn:
            if st.button("Refresh", use_container_width=True, type="primary"):
                st.session_state["briefing_data"] = None

    if st.session_state["briefing_data"] is None:
        with st.spinner("Fetching concurrent API streams..."):
            ok, data = api_request("GET", "/api/integrations/briefing", token=token)
        if not ok:
            st.error(str(data))
            return
        st.session_state["briefing_data"] = data

    data = st.session_state["briefing_data"]
    metrics = data["platform_metrics"]
    ext = data["external_integrations"]

    with st.container(border=True):
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Members", metrics["users_count"])
        m2.metric("Posts", metrics["posts_count"])
        m3.metric("E2EE Msgs", metrics["encrypted_messages_count"])
        m4.metric("Async Fetch", f"{ext['total_concurrent_ms']} ms")

    zen = ext["engineering_note"]
    with st.container(border=True):
        st.markdown(
            f"**{html.escape(zen['source'])}** "
            f"<span class='ig-pill'>{html.escape(zen['status'])} | {zen['latency_ms']} ms</span>",
            unsafe_allow_html=True,
        )
        st.write(zen["quote"])

    hn = ext["headlines"]
    with st.container(border=True):
        st.markdown(
            f"**{html.escape(hn['source'])}** "
            f"<span class='ig-pill'>{html.escape(hn['status'])} | {hn['latency_ms']} ms</span>",
            unsafe_allow_html=True,
        )
        for story in hn.get("stories", []):
            title = html.escape(story["title"])
            url = html.escape(story["url"])
            st.markdown(f"- [{title}]({url}) (`score: {story['score']}`)")

    with st.container(border=True):
        st.markdown("**PyPI Dependency Status (Concurrent Lookups)**")
        for dep in ext["dependencies"]:
            st.write(
                f"{dep['source']} | status: {dep['status']} | version: {dep['version']} | {dep['latency_ms']} ms"
            )


def render_profile_section(user: dict[str, Any], token: str) -> None:
    lan_info = st.session_state.get("lan_info")
    if lan_info is None:
        ok, info_data = api_request("GET", "/api/lan/info", token=token)
        if ok:
            lan_info = info_data
            st.session_state["lan_info"] = lan_info

    own_posts = [
        p for p in st.session_state.get("feed_posts", [])
        if p["author_id"] == user["user_id"]
    ]
    initials = html.escape(get_initials(user["display_name"], user["username"]))
    avatar_color = get_avatar_color(user["username"])
    members_count = lan_info["users_count"] if lan_info else len(st.session_state.get("users_directory", []))
    total_posts = lan_info["posts_count"] if lan_info else st.session_state.get("feed_total", 0)
    total_e2ee = lan_info["encrypted_messages_count"] if lan_info else 0

    with st.container(border=True):
        st.markdown(
            f"<div style='display: flex; align-items: center; gap: 16px;'>"
            f"<div class='ig-avatar-lg' style='background-color: {avatar_color};'>{initials}</div>"
            f"<div>"
            f"<div style='font-size: 1.15rem; font-weight: 700; color: #0F172A;'>@{html.escape(user['username'])}</div>"
            f"<div style='font-size: 0.92rem; font-weight: 600; color: #334155;'>{html.escape(user['display_name'])}</div>"
            f"<div style='margin-top: 0.25rem;'>"
            f"<span class='ig-pill ig-pill-accent'>{html.escape(user.get('department', 'General'))}</span>"
            f"<span class='ig-pill'>{html.escape(user['role'])}</span>"
            f"</div>"
            f"</div>"
            f"</div>"
            f"<div style='margin-top: 0.7rem; font-size: 0.88rem; color: #334155;'>{html.escape(user.get('bio') or 'No bio added yet.')}</div>"
            f"<div class='ig-stat-grid'>"
            f"<div><div class='ig-stat-val'>{total_posts}</div><div class='ig-stat-lbl'>Network Posts</div></div>"
            f"<div><div class='ig-stat-val'>{members_count}</div><div class='ig-stat-lbl'>LAN Members</div></div>"
            f"<div><div class='ig-stat-val'>{total_e2ee}</div><div class='ig-stat-lbl'>E2EE Messages</div></div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with st.expander("Edit Profile"):
        current_dept = user.get("department", "General")
        dept_options = DEPARTMENTS if current_dept in DEPARTMENTS else [current_dept, *DEPARTMENTS]
        with st.form("profile_update_form"):
            new_name = st.text_input("Full Name", value=user["display_name"], max_chars=60)
            new_dept = st.selectbox(
                "Department",
                options=dept_options,
                index=dept_options.index(current_dept),
            )
            new_bio = st.text_area("Bio", value=user["bio"], max_chars=280, height=80)
            save_clicked = st.form_submit_button("Save Profile", use_container_width=True, type="primary")
        if save_clicked:
            ok, updated = api_request(
                "PATCH",
                "/api/users/me",
                token=token,
                json_body={
                    "display_name": new_name,
                    "department": new_dept,
                    "bio": new_bio,
                },
            )
            if ok:
                st.session_state["user"] = updated
                st.success("Profile updated.")
                st.rerun()
            else:
                st.error(str(updated))

    with st.container(border=True):
        st.markdown(
            f"<div class='ig-post-author' style='margin-bottom: 0.5rem;'>{SVG_GRID}Posts Grid ({len(own_posts)} loaded)</div>",
            unsafe_allow_html=True,
        )
        if not own_posts:
            st.caption("No posts authored by you in the loaded feed yet.")
        else:
            cols = st.columns(3)
            for idx, op in enumerate(own_posts):
                with cols[idx % 3]:
                    if op.get("media_filename"):
                        img_bytes = fetch_media_bytes(op["media_filename"])
                        if img_bytes:
                            st.image(img_bytes, use_container_width=True)
                    snippet = html.escape(
                        op["content"][:72] + ("..." if len(op["content"]) > 72 else "")
                    )
                    st.markdown(
                        f"<div class='ig-grid-tile'>"
                        f"<div class='ig-grid-text'>{snippet}</div>"
                        f"<div class='ig-grid-meta'>{op['like_count']} likes | {op['comment_count']} cmts</div>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

    if lan_info:
        with st.container(border=True):
            st.subheader("LAN Access and Mobile URL")
            st.caption("Open this URL on phones or laptops connected to the same Wi-Fi/LAN.")
            st.code(lan_info["web_url"], language="text")
            st.caption(f"Host: {lan_info['hostname']} ({lan_info['lan_ip']}) | API Docs: {lan_info['api_docs_url']}")

    with st.container(border=True):
        st.subheader("Cryptographic Identity")
        st.write(f"Key Fingerprint: {user['key_fingerprint']}")
        st.write("Private Key State: Unlocked in local session memory (AES-256-GCM wrapped at rest)")
        with st.expander("View RSA-2048 Public Key (PEM)"):
            st.code(user["public_key_pem"], language="text")

    with st.container(border=True):
        st.subheader("Security Audit Log (Admin Only)")
        ok, logs = api_request("GET", "/api/admin/audit", token=token, params={"limit": 20})
        if not ok:
            st.info(f"RBAC Enforcement: {logs}")
        else:
            for entry in logs:
                st.markdown(
                    f"`{entry['created_at'][:19]}Z` | **{html.escape(entry['actor'])}** | "
                    f"`{html.escape(entry['action'])}` | {html.escape(entry['detail'])}"
                )


def main() -> None:
    st.set_page_config(
        page_title="IntraSocial",
        layout="centered",
        initial_sidebar_state="collapsed",
    )
    ensure_backend_running(API_BASE_URL)
    inject_instagram_styles()
    init_session_state()

    pending_nav = st.session_state.pop("_pending_nav", None)
    if pending_nav:
        st.session_state["nav_section"] = pending_nav

    user = st.session_state.get("user")
    token = st.session_state.get("token")

    if not user or not token:
        render_auth_view()
        return

    with st.container(border=True):
        top_left, top_right = st.columns([3.5, 1.1])
        with top_left:
            initials = html.escape(get_initials(user["display_name"], user["username"]))
            color = get_avatar_color(user["username"])
            dept = html.escape(user.get("department", "General"))
            st.markdown(
                f"<div style='display: flex; align-items: center; gap: 10px;'>"
                f"<div class='ig-avatar' style='background-color: {color};'>{initials}</div>"
                f"<div>"
                f"<div class='ig-brand' style='font-size: 1.2rem;'>IntraSocial "
                f"<span class='ig-pill ig-pill-ok'>{SVG_SHIELD}LAN E2EE</span></div>"
                f"<div class='ig-brand-sub'>@{html.escape(user['username'])} | {dept} | {html.escape(user['role'])}</div>"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with top_right:
            if st.button("Sign Out", use_container_width=True):
                sign_out()
                st.rerun()

    nav = st.radio(
        "Navigation",
        options=["Feed", "Create", "Messages", "Briefing", "Profile"],
        horizontal=True,
        key="nav_section",
        label_visibility="collapsed",
    )

    if nav == "Feed":
        render_feed_section(user, token)
    elif nav == "Create":
        render_create_section(token)
    elif nav == "Messages":
        render_messages_section(user, token)
    elif nav == "Briefing":
        render_briefing_section(token)
    elif nav == "Profile":
        render_profile_section(user, token)


if __name__ == "__main__":
    main()
