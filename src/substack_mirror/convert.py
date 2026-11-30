"""Turn a blog post into Markdown that python-substack can render.

Pure functions only: nothing here talks to Substack.
"""

import base64
import json
import re
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

from substack_mirror.config import Settings
from substack_mirror.posts import BlogPost, permalink

# [text](target) or ![alt](target "title"). The text excludes "[" so that a
# linked image, [![alt](img)](url), matches on its inner image.
_LINK = re.compile(r'(!?)\[([^\[\]]*)\]\((\S+?)((?:\s+"[^"]*")?)\)')
# An image alone on its line. Most generators show it even when it touches
# the text lines around it, but python-substack only makes an image block
# from an image that is a paragraph of its own.
_IMAGE_LINE = re.compile(r"^[ \t]*!\[[^\[\]]*\]\([^)]*\)[ \t]*$", re.M)
_FENCE = r"^(?P<ticks>`{3,}|~{3,}).*?^(?P=ticks)[ \t]*$"
_FENCED_CODE = re.compile(_FENCE, re.M | re.S)
_INLINE_CODE = re.compile(r"`[^`\n]*`")
# A line break: a trailing backslash, or two or more trailing spaces, before a
# non-blank line. python-substack renders these as spaces, so each becomes a
# hard_break node through python-substack's node-marker comment. Fenced code
# is matched first so its trailing backslashes stay as they are.
_HARD_BREAK_MARKER = "<!-- python-substack-node:v1 {} -->".format(
    base64.urlsafe_b64encode(json.dumps({"type": "hard_break"}).encode()).decode()
)
_FENCE_OR_BREAK = re.compile(rf"(?P<fence>{_FENCE})|(?:(?<!\\)\\|(?<=\S) {{2,}})(?=\n[ \t]*\S)", re.M | re.S)

# Things Substack can't show, checked outside code.
_UNSUPPORTED = (
    (
        re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$", re.M),
        "a Markdown table, which Substack can't show; it will appear as plain text",
    ),
    (
        re.compile(r"\{\{|\{%"),
        "template tags ({{ }} or {% %}, e.g. shortcodes or Liquid); they will appear as plain text",
    ),
    (
        re.compile(r"<(?!https?:|mailto:)[a-zA-Z][\w-]*(\s[^>]*)?/?>"),
        "HTML tags, which are left out on Substack",
    ),
)


@dataclass(frozen=True)
class SubstackDraft:
    title: str
    subtitle: str
    markdown: str
    link: str  # the post on the blog
    warnings: tuple[str, ...]


def _rewrite_target(post: BlogPost, is_image: bool, target: str, settings: Settings, link: str) -> str:
    if urlsplit(target).scheme or target.startswith("//"):
        return target
    if is_image:
        # Absolute file paths, so python-substack uploads them from disk.
        root = settings.static_dir if target.startswith("/") else post.folder
        return quote(str((root / target.lstrip("/")).resolve()))
    if target.startswith("#"):
        # Substack has no matching heading anchors, so point at the blog's.
        return link + target
    if target.startswith("/"):
        return settings.blog_url + target
    return target


def to_substack(post: BlogPost, settings: Settings) -> SubstackDraft:
    link = permalink(post, settings.blog_url, settings.permalink)

    def rewrite(match: re.Match) -> str:
        bang, text, target, title = match.groups()
        return f"{bang}[{text}]({_rewrite_target(post, bang == '!', target, settings, link)}{title})"

    prose = _INLINE_CODE.sub("", _FENCED_CODE.sub("", post.body))
    warnings = tuple(f"contains {what}" for pattern, what in _UNSUPPORTED if pattern.search(prose))

    body = _LINK.sub(rewrite, post.body)
    body = _IMAGE_LINE.sub(lambda m: f"\n{m.group(0).strip()}\n", body).strip()
    body = _FENCE_OR_BREAK.sub(lambda m: m.group("fence") or _HARD_BREAK_MARKER, body)
    if settings.footer:
        body += f"\n\n---\n\n*Originally published at [{urlsplit(settings.blog_url).netloc}]({link}).*"

    return SubstackDraft(
        title=post.title,
        subtitle=post.description,
        markdown=body + "\n",
        link=link,
        warnings=warnings,
    )
