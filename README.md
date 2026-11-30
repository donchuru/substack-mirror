<h1 align="center">
  <img src=".github/logo.svg" alt="substack-mirror" width="696">
</h1>

Keep writing your blog in Markdown. substack-mirror copies each post to your Substack newsletter, and keeps the copy up to date every time you push a change.

It runs as a GitHub Action in your blog's repository. Setup takes about ten minutes: one secret, one workflow file, two URLs.

| When you... | On Substack... |
|---|---|
| push a **new post** | a **draft** appears, with the same title, text, images and footnotes. You give it a look and click Publish, which is when subscribers get the email. |
| push an **edit** to a post | the draft, or the live post, is updated. Nobody is emailed and the publish date stays the same. |
| **delete** a post | nothing happens. substack-mirror never deletes anything. |
| edit a post **inside Substack** | your change is replaced the next time you push that post. Your blog is the source of truth. |

Works out of the box with **Hugo, Jekyll, Astro and Eleventy**, and with any other setup that keeps posts as Markdown files with front matter.

## Read this first

Substack has no official way to publish through an API. substack-mirror signs in with your browser's session cookie and makes the same requests Substack's own editor makes. That has consequences you should know about before using it:

- **It can stop working without notice** if Substack changes how its editor talks to its servers. When that happens, runs fail with an error (and GitHub emails you). Nothing gets half-published.
- **Your cookie is a key to your whole Substack account.** Anyone who has it can do anything you can do on Substack. Keep it in a GitHub secret, never commit it, and don't paste it anywhere else. Signing out of Substack in that browser makes it stop working.
- **Substack hasn't approved this.** Automating their internal endpoints is a gray area under their terms. The risk is to your own account, so use your judgment.
- **It never sends email.** The only way a post reaches your subscribers' inboxes is you clicking Publish in Substack. Updating a published post uses the same request as the editor's Update button, always with email sending switched off.

This project isn't affiliated with Substack.

## Quick start

You need a blog whose posts are Markdown files in a GitHub repository, and a Substack publication you can post to.

### 1. Get your Substack cookie

1. Sign in at [substack.com](https://substack.com) in your browser.
2. Open the developer tools: <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>I</kbd> on Windows and Linux, <kbd>⌥</kbd>+<kbd>⌘</kbd>+<kbd>I</kbd> on a Mac. (In Safari, first turn on Settings → Advanced → "Show features for web developers".)
3. Find the cookies for substack.com:
   - **Chrome, Edge, Brave:** Application tab → Storage → Cookies → `https://substack.com`
   - **Firefox:** Storage tab → Cookies → `https://substack.com`
   - **Safari:** Storage tab → Cookies → `substack.com`
4. Click the row named **`substack.sid`** and copy its whole value from the panel underneath. It starts with `s%3A`. (The table column cuts long values off, so don't copy from the table itself.)

You only need `substack.sid`. Ignore the other cookies.

### 2. Save the cookie as a secret

In your blog's repository on GitHub: **Settings → Secrets and variables → Actions → New repository secret**. Name it `SUBSTACK_COOKIE` and paste the value.

Or, with the [GitHub CLI](https://cli.github.com) from your blog's folder (it asks for the value, so the cookie stays out of your shell history):

```bash
gh secret set SUBSTACK_COOKIE
```

### 3. Add the workflow

Create `.github/workflows/substack-mirror.yml` in your blog's repository with this content, and change the two URLs:

```yaml
name: Substack mirror

on:
  push:
    branches: [main] # your default branch
  workflow_dispatch:
    inputs:
      slug:
        description: "Post to mirror now (leave empty to just check your setup)"
        required: false
  schedule:
    - cron: "0 14 * * 1" # Mondays: fails, and GitHub emails you, if your Substack cookie has expired

# One run at a time, so two quick pushes can't both create a draft for the same post.
concurrency:
  group: substack-mirror
  cancel-in-progress: false

permissions:
  contents: read

jobs:
  mirror:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: donchuru/substack-mirror@v1
        with:
          cookie: ${{ secrets.SUBSTACK_COOKIE }}
          substack-url: https://you.substack.com # ← your Substack
          blog-url: https://example.com # ← your blog
          slug: ${{ inputs.slug }}
```

- **`substack-url`** is your publication's address: what's in the address bar when you look at your newsletter's home page, such as `https://you.substack.com`, or your custom domain if it has one. It is not your profile page (`substack.com/@you`). It's required because many accounts have more than one publication. Substack creates a personal one when you sign up, and it's often not the newsletter you mean.
- **`blog-url`** is your blog's address. It's used for the links back to your posts.
- If your default branch is called `master`, change `branches: [main]`.

Commit the file and push it.

### 4. Check your setup

On GitHub, go to **Actions → Substack mirror → Run workflow**, leave the slug empty, and click **Run workflow**. When it finishes, the log should say something like:

```
Signed in to Substack as Ada; posts will go to https://you.substack.com
Hugo blog: 42 posts in content/posts; links look like https://example.com/posts/{slug}/
```

If it names the wrong generator or folder, or your post links look different, see [Configuration](#configuration).

### 5. Write

Push a new post. About a minute later, a draft appears in your Substack dashboard, and the run's summary page links straight to it. Check that it looks right, then publish it from Substack as usual. That's the moment subscribers get the email.

From then on, every edit you push to that post updates it on Substack.

To mirror a post that already exists without editing it, use **Run workflow** again and enter its slug: the last part of its URL, usually its file or folder name.

## Configuration

All settings are inputs of the action (the `with:` block above).

| Input | Required | What it does |
|---|---|---|
| `cookie` | yes | Your `substack.sid` cookie, from a secret. |
| `substack-url` | yes | The publication to post to. |
| `blog-url` | yes | Your blog's address, for links back to your posts. |
| `preset` | no | `hugo`, `jekyll`, `astro` or `eleventy`. Detected from your repository if left out. |
| `posts-dir` | no | The folder your Markdown posts are in. Defaults to the preset's. |
| `static-dir` | no | The folder that image paths starting with `/` point into. Defaults to the preset's. |
| `permalink` | no | Your post URL pattern, using `{slug}`, `{year}`, `{month}` and `{day}`. Defaults to the preset's. |
| `since` | no | Only mirror posts dated on or after this date, as `YYYY-MM-DD`. |
| `footer` | no | `true` (default) ends each post with "Originally published at example.com", linking to the original. `false` leaves it out. |
| `dry-run` | no | `true` shows what would happen in the log without changing anything on Substack. |
| `slug` | no | Mirror only this post. The example workflow fills it from the manual Run workflow form. |

### Presets

substack-mirror recognizes your generator from a file in your repository, then uses the defaults from that generator's official blog starter:

| Preset | Recognized by | Posts folder | Static folder | Post URLs |
|---|---|---|---|---|
| `hugo` | `hugo.toml` (`.yaml`, `.json`) or `archetypes/` | `content/posts` | `static` | `/posts/{slug}/` |
| `jekyll` | `_config.yml` | `_posts` | the repository root | `/{year}/{month}/{day}/{slug}.html` |
| `astro` | `astro.config.*` | `src/content/blog` | `public` | `/blog/{slug}/` |
| `eleventy` | `eleventy.config.*` or `.eleventy.js` | `content/blog` | `public` | `/blog/{slug}/` |

If your site differs, set the input that differs. For example, a Hugo site with `/:year/:slug/` permalinks:

```yaml
          permalink: /{year}/{slug}/
```

The quickest way to check the URL pattern: open the first draft substack-mirror creates and click the "Originally published at" link at the bottom. It should open your post. A dry run prints the same link.

For any other generator, set `posts-dir`, `static-dir` and `permalink` yourself.

### Which posts are mirrored

- A post is a `.md` or `.markdown` file in the posts folder, or a folder containing an `index.md` (a "page bundle"). The images a post uses are uploaded with it, and changing a file inside a bundle counts as changing its post.
- Only the posts changed by a push are mirrored. Editing an old post mirrors it too, so set `since` if you don't want your archive to show up as drafts as you touch it.
- A post is skipped (the log says why) if it has `draft: true` or `published: false`, has `substack: false`, is dated in the future, has no title, or is dated before `since`.

### Front matter

| Field | Used for |
|---|---|
| `title` | The Substack title. Required. |
| `description` | The Substack subtitle. |
| `date`, `pubDate` or `publishDate` | Skipping future posts, `since`, and `{year}`/`{month}`/`{day}` in links. Jekyll posts also get it from the file name. |
| `slug` | The post's address. Defaults to the file or folder name, without Jekyll's date prefix. |
| `draft: true` or `published: false` | Skips the post. |
| `substack: false` | Skips the post, so it stays on your blog only. |

The Substack post gets the same slug as your blog post, and that's how substack-mirror finds it again on the next push. If you change a post's slug, the next push creates a new draft instead of updating the old one.

## What carries over

These convert to their Substack equivalents:
- headings and paragraphs;
- **bold**, *italic* and ~~strikethrough~~;
- links;
- inline code and code blocks;
- block quotes;
- bulleted and numbered lists;
- footnotes;
- horizontal rules and line breaks;
- images: local files are uploaded to Substack and image URLs are kept. The `"title"` text becomes the caption.

Links that start with `/` point to your blog, and `#section` links point to that section of the post on your blog, because Substack has no matching anchors.

These don't carry over, and the run log shows a warning for any post that uses them:

- **Tables** appear as plain text, because Substack has no tables. A screenshot of the table works instead.
- **Shortcodes and template tags** (`{{< >}}`, `{% %}`) appear as plain text. MDX files (`.mdx`) are ignored.
- **Raw HTML** such as `<iframe>`, `<details>` or embed codes is left out.
- **An image in the middle of a sentence** shows as its alt text. Put images on a line of their own.

## Running it on your computer

substack-mirror is also a command-line tool. It needs Python 3.10 or newer.

```bash
pipx install git+https://github.com/donchuru/substack-mirror
```

In your blog's folder, copy [`.env.example`](.env.example) to `.env` and fill it in. Make sure `.env` is in your `.gitignore`, because it holds your cookie. Then, from that folder:

```bash
substack-mirror check-auth                                 # test your cookie and settings
substack-mirror sync --slug my-first-post --dry-run        # show what would happen
substack-mirror sync --slug my-first-post                  # mirror one post
substack-mirror sync --from HEAD~1                         # mirror the posts changed in the last commit
```

Every setting can be a flag (`--blog-url`) or an environment variable (`SUBSTACK_MIRROR_BLOG_URL`). Run `substack-mirror sync --help` for the full list. The cookie is only read from the environment or `.env`, never from a flag, so it stays out of your shell history.

A dry run without a cookie works offline and shows how each post converts. With a cookie, it also says whether the post would create a draft or update an existing one.

### Other CI services

Install it with pip, provide the same settings as environment variables, and run `substack-mirror sync --from <previous commit> --to <this commit>`. On GitLab CI, for example, that's `--from "$CI_COMMIT_BEFORE_SHA" --to "$CI_COMMIT_SHA"`.

## Keeping it running

- **Cookies expire.** A Substack session usually lasts a long time, but it ends when you sign out of Substack in that browser or Substack resets it. The weekly scheduled run checks the cookie and fails, and GitHub emails you, once it stops working. To fix it, repeat steps 1 and 2 of the quick start.
- **GitHub pauses scheduled runs in public repositories** after 60 days without activity. GitHub emails you when it does. You can turn the workflow back on from the Actions tab.
- **Updates:** `@v1` always points to the latest 1.x release, so fixes reach you automatically.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Substack rejected the cookie" | The cookie expired or wasn't copied whole. Copy a fresh `substack.sid` value and update the secret. |
| "Set substack-url…" or "no publication at…" | The message lists your account's publications. Set `substack-url` to one of them. |
| "Couldn't tell which blog generator…" or "The posts folder … doesn't exist" | Set `preset`, or `posts-dir`. |
| The "Originally published at" link is a 404 | Set `permalink` to match your site's post URLs. |
| An image is missing | Put the image on its own line. Check that the file is in the repository, at a path relative to the post's file (or inside `static-dir` for paths starting with `/`). |
| Nothing happened after a push | Only changed posts are mirrored. The run log says why each post was skipped. Also check the branch name under `on: push`. |
| A post appeared twice | Its slug changed, or two runs overlapped. Keep the `concurrency` block from the example workflow. |
| Any other error from Substack | Substack may have changed something. Please [open an issue](https://github.com/donchuru/substack-mirror/issues) with the run log. Errors never include your cookie. |

## FAQ

**Why not use Substack's import feature?**
It's a one-time, manual import. It doesn't keep posts updated when you edit them.

**Why not Substack's official API?**
Substack's developer API only covers reading public profile data. It has no way to publish.

**Is this bad for SEO?**
Substack doesn't let you point a post's canonical URL at another site, so search engines see two copies. The link back to your blog helps them find the original. Also make sure your blog's own pages declare their canonical URL; most themes do this by default.

**Will it copy my old posts?**
Not on its own. To bring over an old post, run the workflow manually with its slug and it arrives as a draft. Publishing it emails your subscribers and dates it today.

**Can it publish new posts automatically, without me clicking?**
No, on purpose: an email can't be unsent, so a person should look at each post first.

**What about paid posts, sections or tags?**
New drafts are free posts for everyone, in no section, without tags. To change that, set them in Substack before you publish. Later updates only change the title, subtitle and text, so those settings stay as you set them.

## How it works

On each push, substack-mirror asks git which files changed, and works out which posts they belong to. For each post, it:
1. reads the front matter;
2. rewrites the Markdown for Substack: absolute links, local image paths, line breaks;
3. converts it to Substack's document format with [python-substack](https://github.com/ma2za/python-substack), uploading images along the way;
4. looks for a Substack post or draft with the same slug;
5. creates a draft if there isn't one. Otherwise it saves the new version and, for a published post, does what the editor's Update button does, with email sending off.

## Contributing

Issues and pull requests are welcome. To work on it:

```bash
git clone https://github.com/donchuru/substack-mirror && cd substack-mirror
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/pytest
```

Everything that talks to Substack is in [`src/substack_mirror/substack.py`](src/substack_mirror/substack.py), so that's where to look when Substack changes something.

## License

[MIT](LICENSE). Built on [python-substack](https://github.com/ma2za/python-substack).
