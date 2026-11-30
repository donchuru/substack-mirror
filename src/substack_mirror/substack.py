"""The only module that talks to Substack.

Substack has no official publishing API; python-substack replays the web
editor's internal endpoints. If those change, this file is the one to patch.

This client never publishes a draft, never sends email and never deletes:
emails only go out when someone clicks Publish in Substack's editor.
"""

import json
from typing import Optional
from urllib.parse import urlsplit

from substack import Api
from substack.mdrender import markdown_to_doc
from substack.post import Post

from substack_mirror.convert import SubstackDraft

_PAGE = 25
# The dashboard's post lists, and the sort order each one accepts. (The
# library's own get_drafts hits /drafts, which rejects every request.)
_POST_LISTS = (("post_management/published", "post_date"), ("post_management/drafts", "draft_updated_at"))


class PublicationNotFound(Exception):
    pass


def render(markdown: str, api: Optional[Api] = None) -> list[dict]:
    """Substack document blocks for Markdown. With an api, local images are uploaded."""
    blocks = markdown_to_doc(markdown, api=api)
    for block in blocks:
        _tidy_hard_breaks(block)
    return blocks


def _tidy_hard_breaks(node: dict) -> None:
    """Remove what python-substack leaves around hard_break nodes: the space
    from the newline after each one, and a break that ends a block (one before
    a heading or list item, which Markdown ignores)."""
    content = node.get("content")
    if not isinstance(content, list):
        return
    tidied = []
    for child in content:
        if tidied and tidied[-1].get("type") == "hard_break" and child.get("type") == "text":
            child["text"] = child["text"].removeprefix(" ")
            if not child["text"]:
                continue
        tidied.append(child)
    while tidied and tidied[-1].get("type") == "hard_break":
        tidied.pop()
    node["content"] = tidied
    for child in tidied:
        _tidy_hard_breaks(child)


def _host(url: str) -> str:
    parsed = urlsplit(url if "//" in url else f"https://{url}")
    return (parsed.hostname or "").lower().removeprefix("www.")


def publication_hosts(publication: dict) -> list[str]:
    hosts = [f"{publication['subdomain']}.substack.com"]
    if publication.get("custom_domain"):
        hosts.append(_host(publication["custom_domain"]))
    return hosts


def pick_publication(publications: list[dict], url: Optional[str]) -> dict:
    """The publication `url` points at, by subdomain or custom domain.

    There is deliberately no default: Substack gives every account a personal
    publication at signup and marks it primary, so "the main publication" is
    often not the newsletter people mean.
    """
    names = ", ".join(publication_hosts(p)[-1] for p in publications) or "none"
    host = _host(url) if url else ""
    if host in ("", "substack.com"):  # missing, or a profile link like substack.com/@you
        raise PublicationNotFound(
            f"Set substack-url to the publication to post to. This account's publications: {names}."
        )
    for publication in publications:
        if host in publication_hosts(publication):
            return publication
    raise PublicationNotFound(f"This Substack account has no publication at {host}. Its publications: {names}.")


class SubstackClient:
    def __init__(self, cookie: str, substack_url: Optional[str]):
        self._api = Api(cookies_string=cookie)
        self._api.change_publication(pick_publication(self._api.get_user_publications(), substack_url))
        self.publication_url = self._api.publication_url.removesuffix("/api/v1")

    def user_name(self) -> str:
        return self._api.get_user_profile()["name"]

    def editor_url(self, post_id: int) -> str:
        return f"{self.publication_url}/publish/post/{post_id}"

    def find_by_slug(self, slug: str) -> Optional[dict]:
        """The published post or draft with this slug, if any."""
        for endpoint, order_by in _POST_LISTS:
            offset = 0
            while True:
                page = self._api.call(
                    endpoint, "GET", offset=offset, limit=_PAGE, order_by=order_by, order_direction="desc"
                )["posts"]
                for post in page:
                    if post.get("slug") == slug:
                        return post
                if len(page) < _PAGE:
                    break
                offset += _PAGE
        return None

    def create_draft(self, slug: str, draft: SubstackDraft) -> dict:
        post = Post(title=draft.title, subtitle=draft.subtitle, user_id=self._api.get_user_id())
        post.draft_body["content"] = render(draft.markdown, api=self._api)
        created = self._api.post_draft(post.get_draft())
        return self._api.put_draft(created["id"], slug=slug)

    def update(self, post: dict, draft: SubstackDraft) -> None:
        """Overwrite a draft's or published post's title, subtitle and body.

        A published post keeps a live copy (title, body) apart from the editor's
        copy (draft_title, draft_body), so the edit is pushed live the way the
        editor's Update button does it: POST /drafts/{id}/publish. The explicit
        send=False is what stops that call from emailing a post that was
        published web-only; send=True there is "send this post as an email".
        """
        body = {"type": "doc", "content": render(draft.markdown, api=self._api)}
        self._api.put_draft(
            post["id"],
            draft_title=draft.title,
            draft_subtitle=draft.subtitle,
            draft_body=json.dumps(body),
        )
        if post.get("is_published"):
            self._api.publish_draft(post["id"], send=False, share_automatically=False)
