"""Find blog posts on disk, read their front matter, and decide which to mirror."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

import frontmatter

POST_SUFFIXES = (".md", ".markdown")
INDEX_NAMES = ("index.md", "index.markdown")  # a page bundle: posts/my-post/index.md
SECTION_PAGES = ("_index.md", "_index.markdown")  # Hugo section lists, not posts
DATE_KEYS = ("date", "pubDate", "publishDate")
_DATED_NAME = re.compile(r"^(\d{4})-(\d{2})-(\d{2})-(.+)$")


@dataclass(frozen=True)
class BlogPost:
    path: Path
    slug: str
    title: str
    description: str
    date: Optional[datetime]
    draft: bool
    substack: bool
    body: str

    @property
    def folder(self) -> Path:
        """Where relative image paths in the post start from."""
        return self.path.parent


def _as_utc(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    return _as_utc(datetime.fromisoformat(str(value)))


def load(path: Path, dated_filenames: bool = False) -> BlogPost:
    page = frontmatter.load(path)
    name = path.parent.name if path.name in INDEX_NAMES else path.stem
    when = next((page[key] for key in DATE_KEYS if page.get(key)), None)

    dated = _DATED_NAME.match(name) if dated_filenames else None
    if dated:
        year, month, day, name = dated.groups()
        when = when or f"{year}-{month}-{day}"

    return BlogPost(
        path=path,
        slug=str(page.get("slug") or name),
        title=str(page.get("title") or ""),
        description=str(page.get("description") or ""),
        date=_as_utc(when) if when else None,
        draft=page.get("draft") is True or page.get("published") is False,
        substack=page.get("substack") is not False,
        body=page.content,
    )


def skip_reason(post: BlogPost, now: datetime, since: Optional[datetime]) -> Optional[str]:
    """Why a post should not be mirrored, or None if it should."""
    if not post.title:
        return "no title in its front matter"
    if post.draft:
        return "draft"
    if not post.substack:
        return "opted out (substack: false)"
    if post.date and post.date > now:
        return "dated in the future"
    if since and not post.date:
        return "no date, so it can't be checked against since"
    if since and post.date < since:
        return f"dated before {since:%Y-%m-%d} (since)"
    return None


def permalink(post: BlogPost, blog_url: str, pattern: str) -> str:
    fields = {"slug": post.slug}
    if post.date:
        fields.update(year=f"{post.date:%Y}", month=f"{post.date:%m}", day=f"{post.date:%d}")
    try:
        return blog_url + pattern.format(**fields)
    except KeyError as missing:
        raise ValueError(f"permalink uses {{{missing.args[0]}}}, but {post.path.name} has no date") from None


def _post_file(path: Path, posts_dir: Path) -> Optional[Path]:
    """The post a changed file belongs to: the nearest bundle index.md above
    it (so a changed image counts as a change to its post), else the file
    itself if it is a Markdown post."""
    for folder in (path.parent, *path.parent.parents):
        if folder == posts_dir:
            break
        for name in INDEX_NAMES:
            if (folder / name).is_file():
                return folder / name
    if path.suffix in POST_SUFFIXES and path.name not in SECTION_PAGES and path.is_file():
        return path
    return None


def post_files_for(changed: Iterable[str], repo_root: Path, posts_dir: Path) -> list[Path]:
    """Map changed repo paths (from git) to the posts they belong to."""
    found = set()
    for rel in changed:
        path = (repo_root / rel).resolve()
        if posts_dir in path.parents:
            post = _post_file(path, posts_dir)
            if post:
                found.add(post)
    return sorted(found)


def all_post_files(posts_dir: Path) -> list[Path]:
    return sorted({p for p in posts_dir.rglob("*") if p.suffix in POST_SUFFIXES and _post_file(p, posts_dir) == p})


def post_file_for_slug(slug: str, posts_dir: Path, dated_filenames: bool = False) -> Path:
    for path in all_post_files(posts_dir):
        if load(path, dated_filenames).slug == slug:
            return path
    raise FileNotFoundError(f"No post with slug {slug!r} in {posts_dir}")
