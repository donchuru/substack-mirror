"""Settings for a run: CLI flags, falling back to SUBSTACK_MIRROR_* environment
variables (which is how the GitHub Action passes its inputs). All environment
reading lives in this module.
"""

import argparse
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

_ENV_PREFIX = "SUBSTACK_MIRROR_"

IN_GITHUB_ACTIONS = os.environ.get("GITHUB_ACTIONS") == "true"
STEP_SUMMARY_PATH = os.environ.get("GITHUB_STEP_SUMMARY")


class ConfigError(Exception):
    """A setting is missing or wrong. The message says how to fix it."""


@dataclass(frozen=True)
class Preset:
    posts_dir: str
    static_dir: str
    permalink: str
    dated_filenames: bool = False  # Jekyll: _posts/2024-01-31-my-post.md


# Defaults follow each generator's official blog starter.
PRESETS = {
    "hugo": Preset("content/posts", "static", "/posts/{slug}/"),
    "jekyll": Preset("_posts", ".", "/{year}/{month}/{day}/{slug}.html", dated_filenames=True),
    "astro": Preset("src/content/blog", "public", "/blog/{slug}/"),
    "eleventy": Preset("content/blog", "public", "/blog/{slug}/"),
}

_PRESET_MARKERS = {
    "hugo": ("hugo.toml", "hugo.yaml", "hugo.yml", "hugo.json", "archetypes"),
    "jekyll": ("_config.yml", "_config.yaml"),
    "astro": ("astro.config.mjs", "astro.config.js", "astro.config.ts", "astro.config.mts"),
    "eleventy": ("eleventy.config.js", "eleventy.config.mjs", "eleventy.config.cjs", ".eleventy.js"),
}


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    blog_url: str
    substack_url: Optional[str]
    preset: Optional[str]
    posts_dir: Path
    static_dir: Path
    permalink: str
    dated_filenames: bool
    since: Optional[datetime]
    footer: bool
    dry_run: bool
    cookie: Optional[str]


def detect_preset(repo_root: Path) -> Optional[str]:
    for name, markers in _PRESET_MARKERS.items():
        if any((repo_root / marker).exists() for marker in markers):
            return name
    return None


def normalize_cookie(value: Optional[str]) -> Optional[str]:
    """Accept the bare substack.sid value or "substack.sid=<value>"."""
    value = (value or "").strip().strip("\"'")
    if not value:
        return None
    return value if value.startswith("substack.sid=") else f"substack.sid={value}"


def _env(name: str) -> Optional[str]:
    return os.environ.get(_ENV_PREFIX + name, "").strip() or None


def _env_flag(name: str, default: bool) -> bool:
    value = _env(name)
    return default if value is None else value.lower() in ("1", "true", "yes")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Register the shared settings, each defaulting to its environment variable."""
    load_dotenv(Path.cwd() / ".env")
    parser.add_argument("--blog-url", default=_env("BLOG_URL"), help="your blog's address, e.g. https://example.com")
    parser.add_argument(
        "--substack-url", default=_env("SUBSTACK_URL"), help="your publication, e.g. https://you.substack.com"
    )
    parser.add_argument("--preset", default=_env("PRESET"), help=f"one of {', '.join(PRESETS)} (default: detected)")
    parser.add_argument("--posts-dir", default=_env("POSTS_DIR"), help="folder holding your posts")
    parser.add_argument("--static-dir", default=_env("STATIC_DIR"), help="folder that /images/... paths point into")
    parser.add_argument(
        "--permalink", default=_env("PERMALINK"), help="post URL pattern using {slug} {year} {month} {day}"
    )
    parser.add_argument("--since", default=_env("SINCE"), help="only mirror posts dated on or after YYYY-MM-DD")
    parser.add_argument(
        "--no-footer",
        dest="footer",
        action="store_false",
        default=_env_flag("FOOTER", True),
        help='leave out the "Originally published at" line',
    )
    parser.add_argument(
        "--dry-run", action="store_true", default=_env_flag("DRY_RUN", False), help="show what would happen"
    )


def load(args: argparse.Namespace, repo_root: Path) -> Settings:
    blog_url = (args.blog_url or "").rstrip("/")
    if not blog_url.startswith(("http://", "https://")):
        raise ConfigError(
            "Set your blog's address, starting with https:// (the action's blog-url input, "
            f"--blog-url, or {_ENV_PREFIX}BLOG_URL)."
        )

    preset_name = args.preset or detect_preset(repo_root)
    if preset_name is not None and preset_name not in PRESETS:
        raise ConfigError(f"Unknown preset {preset_name!r}. Use one of: {', '.join(PRESETS)}.")
    preset = PRESETS.get(preset_name)
    if preset is None and not args.posts_dir:
        raise ConfigError(
            f"Couldn't tell which blog generator this repo uses. Set preset ({', '.join(PRESETS)}), "
            "or set posts-dir, static-dir and permalink yourself."
        )

    posts_dir = (repo_root / (args.posts_dir or preset.posts_dir)).resolve()
    if not posts_dir.is_dir():
        raise ConfigError(
            f"The posts folder {posts_dir.relative_to(repo_root.resolve())} doesn't exist. "
            "Set posts-dir to the folder your Markdown posts are in."
        )

    since = None
    if args.since:
        try:
            since = datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc)
        except ValueError:
            raise ConfigError(f"since must be a date like 2026-01-31, not {args.since!r}.") from None

    return Settings(
        repo_root=repo_root.resolve(),
        blog_url=blog_url,
        substack_url=args.substack_url,
        preset=preset_name,
        posts_dir=posts_dir,
        static_dir=(repo_root / (args.static_dir or (preset.static_dir if preset else "."))).resolve(),
        permalink=args.permalink or (preset.permalink if preset else "/{slug}/"),
        dated_filenames=bool(preset and preset.dated_filenames),
        since=since,
        footer=args.footer,
        dry_run=args.dry_run,
        cookie=cookie(),
    )


def cookie() -> Optional[str]:
    """The session cookie. Only ever read from the environment, never a flag,
    so it stays out of shell history and process listings."""
    return normalize_cookie(_env("COOKIE"))
