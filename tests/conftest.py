from dataclasses import replace
from pathlib import Path

import pytest

from substack_mirror.config import Settings

BASE = Settings(
    repo_root=Path("/repo"),
    blog_url="https://blog.example",
    substack_url=None,
    preset="hugo",
    posts_dir=Path("/repo/content/posts"),
    static_dir=Path("/repo/static"),
    permalink="/posts/{slug}/",
    dated_filenames=False,
    since=None,
    footer=True,
    dry_run=False,
    cookie=None,
)


@pytest.fixture
def settings():
    def make(**overrides) -> Settings:
        return replace(BASE, **overrides)

    return make


def write_post(path: Path, front_matter: str = 'title: "A Post"\ndate: 2026-11-30T11:30:03+00:00\n', body="Hello."):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{front_matter}---\n{body}\n")
    return path
