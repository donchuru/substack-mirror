from datetime import datetime, timezone
from pathlib import Path

import pytest

from substack_mirror.convert import to_substack
from substack_mirror.posts import BlogPost
from substack_mirror.substack import render


def make_post(body, path=Path("/repo/content/posts/trip/index.md"), description="", date=None):
    return BlogPost(
        path=path,
        slug="trip",
        title="Trip",
        description=description,
        date=date or datetime(2026, 11, 30, tzinfo=timezone.utc),
        draft=False,
        substack=True,
        body=body,
    )


@pytest.fixture
def convert(settings):
    def run(body, **overrides):
        post_fields = {k: overrides.pop(k) for k in ("path", "description", "date") if k in overrides}
        return to_substack(make_post(body, **post_fields), settings(**overrides))

    return run


def inline(block):
    return [(node["type"], node.get("text")) for node in block["content"]]


def test_links_to_the_blog_become_absolute(convert):
    md = convert("See [music](/music-i-enjoy) and [jump](#section).").markdown

    assert "[music](https://blog.example/music-i-enjoy)" in md
    assert "[jump](https://blog.example/posts/trip/#section)" in md


def test_external_links_are_untouched(convert):
    body = "[wiki](https://en.wikipedia.org/wiki/Foo_(bar)) and [mail](mailto:a@b.c)"

    assert convert(body).markdown.startswith(body)


def test_images_resolve_to_files_next_to_the_post_or_in_static(convert):
    md = convert('![a](images/photo.jpg "A caption")\n\n![b](/images/docker/xkcd.png)').markdown

    assert '![a](/repo/content/posts/trip/images/photo.jpg "A caption")' in md
    assert "![b](/repo/static/images/docker/xkcd.png)" in md


def test_remote_and_linked_images(convert):
    md = convert("![r](https://cdn.example/a.png)\n\n[![l](pic.png)](https://example.com)").markdown

    assert "![r](https://cdn.example/a.png)" in md
    assert "[![l](/repo/content/posts/trip/pic.png)](https://example.com)" in md


def test_image_touching_text_lines_becomes_its_own_image_block(convert):
    doc = render(convert("Look at this:\n![pic](https://cdn.example/a.png)\nNice, right?").markdown)

    assert [block["type"] for block in doc[:3]] == ["paragraph", "captionedImage", "paragraph"]


def test_footnotes_survive(convert):
    body = "Claim.[^1]\n\n[^1]: Source."

    assert convert(body).markdown.startswith(body)


def test_footer_links_back_to_the_post_using_the_permalink_pattern(convert):
    draft = convert("Body.", permalink="/{year}/{month}/{slug}.html")

    assert draft.link == "https://blog.example/2026/11/trip.html"
    assert draft.markdown.endswith(f"---\n\n*Originally published at [blog.example]({draft.link}).*\n")


def test_footer_can_be_turned_off(convert):
    assert convert("Body.", footer=False).markdown == "Body.\n"


def test_title_and_subtitle_come_from_front_matter(convert):
    draft = convert("Body.", description="A subtitle")

    assert (draft.title, draft.subtitle) == ("Trip", "A subtitle")


def test_line_breaks_become_hard_breaks_without_stray_spaces(convert):
    body = "[PF wiki](https://a.example)\\\n[PFC wiki](https://b.example)  \nplain text"

    assert inline(render(convert(body).markdown)[0]) == [
        ("text", "PF wiki"),
        ("hard_break", None),
        ("text", "PFC wiki"),
        ("hard_break", None),
        ("text", "plain text"),
    ]


def test_line_breaks_in_quotes_are_kept(convert):
    doc = render(convert("> first line  \n> second line").markdown)

    assert inline(doc[0]["content"][0]) == [("text", "first line"), ("hard_break", None), ("text", "second line")]


def test_line_break_before_a_new_block_is_dropped(convert):
    doc = render(convert("- one  \n- two\n\nHappy driving!\\\n## References").markdown)

    assert inline(doc[0]["content"][0]["content"][0]) == [("text", "one")]
    assert inline(doc[1]) == [("text", "Happy driving!")]
    assert doc[2]["type"] == "heading"


def test_code_blocks_keep_trailing_backslashes(convert):
    doc = render(convert("```sh\nls \\\n  -la\n```").markdown)

    assert doc[0]["content"][0]["text"] == "ls \\\n  -la"


@pytest.mark.parametrize(
    "body, expected",
    [
        ("| a | b |\n|---|:---:|\n| 1 | 2 |", "table"),
        ("{{< youtube abc >}}", "template tags"),
        ("{% include note.html %}", "template tags"),
        ('<iframe src="https://x"></iframe>', "HTML tags"),
    ],
)
def test_unsupported_content_produces_a_warning(convert, body, expected):
    (warning,) = convert(body).warnings

    assert expected in warning


def test_no_warnings_for_code_autolinks_or_pipes_in_prose(convert):
    body = "No | table | here, <https://example.com>, `List<String>` and\n\n```\n{{ code }} <div>\n```"

    assert convert(body).warnings == ()
