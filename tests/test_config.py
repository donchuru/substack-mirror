import argparse
from datetime import datetime, timezone

import pytest

from substack_mirror import config
from substack_mirror.config import ConfigError, detect_preset, load, normalize_cookie


def parse(monkeypatch, tmp_path, argv=(), **env):
    monkeypatch.chdir(tmp_path)  # no stray .env from the real working directory
    for name in ("BLOG_URL", "SUBSTACK_URL", "PRESET", "POSTS_DIR", "STATIC_DIR", "PERMALINK", "SINCE", "FOOTER",
                 "DRY_RUN", "COOKIE"):
        monkeypatch.delenv(f"SUBSTACK_MIRROR_{name}", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(f"SUBSTACK_MIRROR_{name}", value)
    parser = argparse.ArgumentParser()
    config.add_arguments(parser)
    return parser.parse_args(list(argv))


@pytest.mark.parametrize(
    "marker, preset",
    [
        ("hugo.toml", "hugo"),
        ("archetypes/default.md", "hugo"),
        ("_config.yml", "jekyll"),
        ("astro.config.mjs", "astro"),
        ("eleventy.config.js", "eleventy"),
        (".eleventy.js", "eleventy"),
    ],
)
def test_detect_preset(tmp_path, marker, preset):
    (tmp_path / marker).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / marker).write_text("")

    assert detect_preset(tmp_path) == preset


def test_detect_preset_none(tmp_path):
    assert detect_preset(tmp_path) is None


@pytest.mark.parametrize(
    "value, expected",
    [
        ("s%3Aabc.def", "substack.sid=s%3Aabc.def"),
        ("substack.sid=s%3Aabc", "substack.sid=s%3Aabc"),
        ('  "s%3Aabc"  ', "substack.sid=s%3Aabc"),
        ("", None),
        (None, None),
    ],
)
def test_normalize_cookie(value, expected):
    assert normalize_cookie(value) == expected


def test_load_uses_the_detected_preset_and_env_vars(monkeypatch, tmp_path):
    (tmp_path / "_config.yml").write_text("")
    (tmp_path / "_posts").mkdir()
    args = parse(monkeypatch, tmp_path, BLOG_URL="https://blog.example/", COOKIE="s%3Aabc", SINCE="2026-01-31")

    settings = load(args, tmp_path)

    assert settings.preset == "jekyll"
    assert settings.posts_dir == (tmp_path / "_posts").resolve()
    assert settings.static_dir == tmp_path.resolve()
    assert settings.permalink == "/{year}/{month}/{day}/{slug}.html"
    assert settings.dated_filenames
    assert settings.blog_url == "https://blog.example"
    assert settings.cookie == "substack.sid=s%3Aabc"
    assert settings.since == datetime(2026, 1, 31, tzinfo=timezone.utc)
    assert (settings.footer, settings.dry_run) == (True, False)


def test_flags_override_presets_and_env(monkeypatch, tmp_path):
    (tmp_path / "hugo.toml").write_text("")
    (tmp_path / "blog").mkdir()
    argv = ["--posts-dir", "blog", "--permalink", "/{slug}.html", "--no-footer", "--dry-run"]
    args = parse(monkeypatch, tmp_path, argv, BLOG_URL="https://blog.example", POSTS_DIR="ignored")

    settings = load(args, tmp_path)

    assert settings.posts_dir == (tmp_path / "blog").resolve()
    assert settings.static_dir == (tmp_path / "static").resolve()
    assert settings.permalink == "/{slug}.html"
    assert (settings.footer, settings.dry_run) == (False, True)


def test_footer_and_dry_run_from_env(monkeypatch, tmp_path):
    (tmp_path / "hugo.toml").write_text("")
    (tmp_path / "content" / "posts").mkdir(parents=True)
    args = parse(monkeypatch, tmp_path, BLOG_URL="https://b.example", FOOTER="false", DRY_RUN="true")

    settings = load(args, tmp_path)

    assert (settings.footer, settings.dry_run) == (False, True)


@pytest.mark.parametrize(
    "files, env, message",
    [
        (["hugo.toml"], {}, "blog's address"),
        (["hugo.toml"], {"BLOG_URL": "blog.example"}, "https://"),
        ([], {"BLOG_URL": "https://b.example"}, "Couldn't tell which blog generator"),
        (["hugo.toml"], {"BLOG_URL": "https://b.example"}, "content/posts doesn't exist"),
        (["hugo.toml"], {"BLOG_URL": "https://b.example", "PRESET": "gatsby"}, "Unknown preset"),
        (["_config.yml", "_posts/"], {"BLOG_URL": "https://b.example", "SINCE": "last week"}, "since must be a date"),
    ],
)
def test_load_explains_bad_settings(monkeypatch, tmp_path, files, env, message):
    for name in files:
        if name.endswith("/"):
            (tmp_path / name).mkdir()
        else:
            (tmp_path / name).write_text("")
    args = parse(monkeypatch, tmp_path, **env)

    with pytest.raises(ConfigError, match=message):
        load(args, tmp_path)
