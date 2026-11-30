from datetime import datetime, timezone

import pytest

from conftest import write_post
from substack_mirror.posts import load, permalink, post_file_for_slug, post_files_for, skip_reason

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
TITLED = 'title: "A Post"\n'


@pytest.fixture
def posts_dir(tmp_path):
    return tmp_path / "content" / "posts"


def test_slug_comes_from_bundle_folder_or_file_name(posts_dir):
    assert load(write_post(posts_dir / "my-bundle" / "index.md")).slug == "my-bundle"
    assert load(write_post(posts_dir / "single.md")).slug == "single"


def test_front_matter_slug_wins(posts_dir):
    assert load(write_post(posts_dir / "x.md", TITLED + "slug: custom\n")).slug == "custom"


def test_body_excludes_front_matter(posts_dir):
    post = load(write_post(posts_dir / "x.md", body="Just the body."))

    assert (post.title, post.body) == ("A Post", "Just the body.")


def test_jekyll_dated_file_names_give_slug_and_date(tmp_path):
    post = load(write_post(tmp_path / "_posts" / "2024-03-05-hello-world.md", TITLED), dated_filenames=True)

    assert post.slug == "hello-world"
    assert post.date == datetime(2024, 3, 5, tzinfo=timezone.utc)


def test_date_prefix_is_kept_when_not_using_dated_file_names(posts_dir):
    assert load(write_post(posts_dir / "2024-03-05-hello.md", TITLED)).slug == "2024-03-05-hello"


def test_astro_pub_date_and_date_only_values(posts_dir):
    post = load(write_post(posts_dir / "x.md", TITLED + "pubDate: 2026-11-30\n"))

    assert post.date == datetime(2026, 11, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "front_matter, expected",
    [
        (TITLED + "date: 2026-11-30\n", None),
        ("date: 2026-11-30\n", "no title in its front matter"),
        (TITLED + "draft: true\n", "draft"),
        (TITLED + "published: false\n", "draft"),
        (TITLED + "substack: false\n", "opted out (substack: false)"),
        (TITLED + "date: 2026-12-25\n", "dated in the future"),
    ],
)
def test_skip_reason(posts_dir, front_matter, expected):
    assert skip_reason(load(write_post(posts_dir / "x.md", front_matter)), NOW, since=None) == expected


def test_since_skips_older_and_undated_posts(posts_dir):
    since = datetime(2026, 11, 29, tzinfo=timezone.utc)
    newer = load(write_post(posts_dir / "a.md", TITLED + "date: 2026-11-30\n"))
    older = load(write_post(posts_dir / "b.md", TITLED + "date: 2026-11-01\n"))
    undated = load(write_post(posts_dir / "c.md", TITLED))

    assert skip_reason(newer, NOW, since) is None
    assert "since" in skip_reason(older, NOW, since)
    assert "no date" in skip_reason(undated, NOW, since)
    assert skip_reason(undated, NOW, since=None) is None


def test_permalink_patterns(posts_dir):
    post = load(write_post(posts_dir / "trip.md", TITLED + "date: 2024-03-05\n"))
    undated = load(write_post(posts_dir / "u.md", TITLED))

    assert permalink(post, "https://b.example", "/posts/{slug}/") == "https://b.example/posts/trip/"
    assert permalink(post, "https://b.example", "/{year}/{month}/{day}/{slug}.html") == (
        "https://b.example/2024/03/05/trip.html"
    )
    with pytest.raises(ValueError, match="has no date"):
        permalink(undated, "https://b.example", "/{year}/{slug}/")


def test_changed_files_map_to_their_posts(tmp_path, posts_dir):
    bundle = write_post(posts_dir / "trip" / "index.md")
    nested = write_post(posts_dir / "2024" / "deep" / "index.md")
    single = write_post(posts_dir / "single.md")
    write_post(posts_dir / "_index.md")
    changed = [
        "content/posts/trip/images/photo.jpg",
        "content/posts/trip/notes.md",  # a page resource inside the bundle
        "content/posts/2024/deep/img/a/b.png",
        "content/posts/single.md",
        "content/posts/_index.md",
        "content/posts/deleted.md",
        "content/about.md",
        "hugo.yaml",
    ]
    (posts_dir / "trip" / "notes.md").write_text("notes")

    assert post_files_for(changed, tmp_path, posts_dir.resolve()) == sorted(
        [bundle.resolve(), nested.resolve(), single.resolve()]
    )


def test_post_file_for_slug(posts_dir):
    path = write_post(posts_dir / "file-name.md", TITLED + "slug: custom\n")
    write_post(posts_dir / "_index.md")

    assert post_file_for_slug("custom", posts_dir) == path
    with pytest.raises(FileNotFoundError):
        post_file_for_slug("missing", posts_dir)
