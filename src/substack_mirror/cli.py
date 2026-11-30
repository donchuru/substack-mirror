"""Mirror Markdown blog posts to Substack.

    substack-mirror sync --from <sha> --to <sha>   mirror the posts changed between two commits
    substack-mirror sync --slug <slug>             mirror one post
    substack-mirror check-auth                     check your cookie, publication and blog settings

New posts become Substack drafts (you click Publish, which sends the email).
Edits update the draft, or the live post without emailing anyone.
"""

import argparse
import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from substack.exceptions import SubstackAPIException, SubstackException

from substack_mirror import __version__, config
from substack_mirror.config import ConfigError, Settings
from substack_mirror.convert import to_substack
from substack_mirror.posts import all_post_files, load, post_file_for_slug, post_files_for, skip_reason
from substack_mirror.substack import PublicationNotFound, SubstackClient, render

log = logging.getLogger("substack_mirror")

_COOKIE_HELP = (
    "Set your Substack cookie in SUBSTACK_MIRROR_COOKIE (the action's cookie input). "
    "See 'Get your Substack cookie' in the README."
)


def _git(*args: str, repo_root: Path, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo_root, check=check, capture_output=True, text=True)


def changed_files(from_sha: str, to_sha: str, repo_root: Path) -> list[str]:
    if set(from_sha) == {"0"}:
        log.info("This push has no earlier commit to compare with, so nothing was mirrored. Use --slug to mirror a post.")
        return []
    if _git("cat-file", "-e", f"{from_sha}^{{commit}}", repo_root=repo_root, check=False).returncode:
        # Shallow checkouts (the GitHub default) lack the "before" commit.
        _git("fetch", "--no-tags", "--depth=1", "origin", from_sha, repo_root=repo_root)
    diff = _git("diff", "--name-only", "--diff-filter=AMR", from_sha, to_sha, repo_root=repo_root)
    return diff.stdout.split()


def _warn(path: Path, message: str) -> None:
    if config.IN_GITHUB_ACTIONS:
        print(f"::warning file={path}::{message}", flush=True)
    else:
        log.warning("warning: %s %s", path, message)


def _write_summary(lines: list[str]) -> None:
    if config.STEP_SUMMARY_PATH and lines:
        with open(config.STEP_SUMMARY_PATH, "a") as f:
            f.write("### Substack mirror\n\n" + "\n".join(f"- {line}" for line in lines) + "\n")


def _describe(blocks: list[dict]) -> str:
    def count(nodes, kind):
        return sum((n.get("type") == kind) + count(n.get("content") or [], kind) for n in nodes if isinstance(n, dict))

    return f"{len(blocks)} blocks, {count(blocks, 'captionedImage')} images, {count(blocks, 'footnote')} footnotes"


def sync(settings: Settings, files: list[Path]) -> None:
    if not settings.cookie and not settings.dry_run:
        raise ConfigError(f"{_COOKIE_HELP} Or add --dry-run to preview without it.")
    client = SubstackClient(settings.cookie, settings.substack_url) if settings.cookie else None
    if client:
        log.info("Mirroring to %s", client.publication_url)
    now = datetime.now(timezone.utc)
    summary = []

    for path in files:
        rel = path.relative_to(settings.repo_root)
        post = load(path, settings.dated_filenames)
        reason = skip_reason(post, now, settings.since)
        if reason:
            log.info("skip %s: %s", rel, reason)
            continue

        draft = to_substack(post, settings)
        for warning in draft.warnings:
            _warn(rel, warning)
        existing = client.find_by_slug(post.slug) if client else None
        state = "live post" if existing and existing.get("is_published") else "draft"

        if settings.dry_run:
            action = "would sync" if client is None else f"would update {state}" if existing else "would create draft"
            log.info(
                "[dry run] %s %r (%s): %s; footer links to %s",
                action, post.title, post.slug, _describe(render(draft.markdown)), draft.link,
            )
            continue

        if existing:
            client.update(existing, draft)
            action, post_id = f"updated {state}", existing["id"]
        else:
            action, post_id = "created draft", client.create_draft(post.slug, draft)["id"]
        log.info("%s %r: %s", action, post.title, client.editor_url(post_id))
        summary.append(f"{action} [{post.title}]({client.editor_url(post_id)})")

    _write_summary(summary)


def check(args: argparse.Namespace, repo_root: Path) -> None:
    cookie = config.cookie()
    if not cookie:
        raise ConfigError(_COOKIE_HELP)
    client = SubstackClient(cookie, args.substack_url)
    log.info("Signed in to Substack as %s; posts will go to %s", client.user_name(), client.publication_url)
    if not args.blog_url:
        log.info("Set blog-url to also check your blog settings.")
        return
    settings = config.load(args, repo_root)
    posts = all_post_files(settings.posts_dir)
    log.info(
        "%s blog: %d posts in %s; links look like %s%s",
        (settings.preset or "custom").capitalize(),
        len(posts),
        settings.posts_dir.relative_to(settings.repo_root),
        settings.blog_url,
        settings.permalink,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="substack-mirror", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    shared = argparse.ArgumentParser(add_help=False)
    config.add_arguments(shared)
    commands = parser.add_subparsers(dest="command", required=True)

    sync_cmd = commands.add_parser("sync", parents=[shared], help="mirror posts to Substack")
    which = sync_cmd.add_mutually_exclusive_group(required=True)
    which.add_argument("--slug", help="mirror the post with this slug")
    which.add_argument("--from", dest="from_sha", metavar="SHA", help="mirror posts changed since this commit")
    sync_cmd.add_argument("--to", dest="to_sha", metavar="SHA", default="HEAD", help="...up to this one (default HEAD)")

    commands.add_parser("check-auth", parents=[shared], help="check your cookie, publication and blog settings")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    repo_root = Path.cwd()
    try:
        if args.command == "check-auth":
            check(args, repo_root)
            return 0
        settings = config.load(args, repo_root)
        if args.slug:
            files = [post_file_for_slug(args.slug, settings.posts_dir, settings.dated_filenames)]
        else:
            changed = changed_files(args.from_sha, args.to_sha, repo_root)
            files = post_files_for(changed, settings.repo_root, settings.posts_dir)
        if not files:
            log.info("No changed posts.")
            return 0
        sync(settings, files)
        return 0
    except (ConfigError, PublicationNotFound, FileNotFoundError, ValueError) as error:
        log.error("error: %s", error)
    except SubstackAPIException as error:
        if error.status_code in (401, 403):
            log.error("error: Substack rejected the cookie; it has probably expired. Copy a fresh one (see the README).")
        else:
            log.error("error: Substack returned an error: %s", error)
    except SubstackException as error:
        log.error("error: %s", error)
    except subprocess.CalledProcessError as error:
        log.error("error: git %s failed: %s", " ".join(error.cmd[1:]), error.stderr.strip())
    return 1
