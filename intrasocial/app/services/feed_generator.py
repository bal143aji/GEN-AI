"""Lazy Python generators for memory-efficient social media feed loading."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator

from app.models.entities import Post
from app.storage.database import DatabaseRepository


@dataclass(frozen=True)
class FeedBatch:
    """One lazily yielded batch from the social feed generator."""

    posts: list[Post]
    offset: int
    next_offset: int
    has_more: bool


def iter_posts(
    repo: DatabaseRepository,
    page_size: int = 10,
    start_row: int = 0,
) -> Iterator[Post]:
    """Lazily yield Post objects from storage in bounded database pages."""
    if page_size < 1:
        raise ValueError("page_size must be at least 1.")
    cursor = max(0, start_row)
    while True:
        page = repo.fetch_posts_page(offset=cursor, limit=page_size)
        if not page:
            break
        yield from page
        if len(page) < page_size:
            break
        cursor += len(page)


def filter_posts(
    posts: Iterable[Post],
    tag: str | None = None,
    query: str | None = None,
    author_ids: set[str] | None = None,
) -> Iterator[Post]:
    """Composable generator pipeline filtering posts lazily by tag, search query, and authors."""
    clean_tag = tag.strip().lower() if tag and tag.strip() else None
    clean_query = query.strip() if query and query.strip() else None
    for post in posts:
        if author_ids is not None and post.author_id not in author_ids:
            continue
        if post.matches(tag=clean_tag, query=clean_query):
            yield post


def stream_feed_batches(
    repo: DatabaseRepository,
    batch_size: int = 5,
    tag: str | None = None,
    query: str | None = None,
    author_ids: set[str] | None = None,
) -> Iterator[FeedBatch]:
    """Yield fixed-size FeedBatch slices lazily using a one-item lookahead to determine has_more."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    stream = filter_posts(
        iter_posts(repo, page_size=max(batch_size * 2, 10)),
        tag=tag,
        query=query,
        author_ids=author_ids,
    )
    offset = 0

    try:
        lookahead = next(stream)
    except StopIteration:
        return

    while True:
        batch: list[Post] = [lookahead]
        has_more = False
        for _ in range(batch_size - 1):
            try:
                batch.append(next(stream))
            except StopIteration:
                return_batch = FeedBatch(
                    posts=batch,
                    offset=offset,
                    next_offset=offset + len(batch),
                    has_more=False,
                )
                yield return_batch
                return

        try:
            lookahead = next(stream)
            has_more = True
        except StopIteration:
            has_more = False

        yield FeedBatch(
            posts=batch,
            offset=offset,
            next_offset=offset + len(batch),
            has_more=has_more,
        )
        offset += len(batch)
        if not has_more:
            return


def get_feed_batch(
    repo: DatabaseRepository,
    cursor: int = 0,
    batch_size: int = 5,
    tag: str | None = None,
    query: str | None = None,
    author_ids: set[str] | None = None,
) -> FeedBatch:
    """Pull a specific batch starting at the logical matching-post cursor via the generator."""
    target_batch_index = max(0, cursor) // max(1, batch_size)
    generator = stream_feed_batches(
        repo=repo,
        batch_size=batch_size,
        tag=tag,
        query=query,
        author_ids=author_ids,
    )
    for idx, batch in enumerate(generator):
        if idx == target_batch_index:
            return batch
    return FeedBatch(posts=[], offset=cursor, next_offset=cursor, has_more=False)

