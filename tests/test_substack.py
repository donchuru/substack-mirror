import pytest

from substack_mirror.substack import PublicationNotFound, pick_publication

PUBLICATIONS = [
    {"subdomain": "alice", "custom_domain": None},
    {"subdomain": "bobnews", "custom_domain": "www.bob.example"},
]


@pytest.mark.parametrize(
    "url, subdomain",
    [
        ("https://alice.substack.com", "alice"),
        ("alice.substack.com/", "alice"),
        ("https://bob.example", "bobnews"),
        ("https://www.bob.example/p/some-post", "bobnews"),
        ("https://bobnews.substack.com", "bobnews"),
    ],
)
def test_matches_by_subdomain_or_custom_domain(url, subdomain):
    assert pick_publication(PUBLICATIONS, url)["subdomain"] == subdomain


@pytest.mark.parametrize("url", [None, "", "https://substack.com/@alice", "https://substack.com/home/post/p-123"])
def test_missing_url_or_a_profile_link_asks_for_the_publication(url):
    with pytest.raises(PublicationNotFound, match=r"Set substack-url.*alice\.substack\.com, bob\.example"):
        pick_publication(PUBLICATIONS, url)


def test_unknown_publication_lists_the_accounts_publications():
    with pytest.raises(PublicationNotFound, match=r"no publication at carol\.substack\.com.*alice\.substack\.com, bob\.example"):
        pick_publication(PUBLICATIONS, "https://carol.substack.com")
