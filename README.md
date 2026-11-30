<h1 align="center">
  <img src=".github/logo.svg" alt="substack-mirror" width="696">
</h1>

`substack-mirror` copies the content of your blog post to your Substack newsletter, and keeps the copy up to date every time you push a change.

It runs as a GitHub Action in your blog's repo, and takes about 10 minutes to set up.

When you push a new post, a draft shows up on Substack with the same title, text, images and footnotes. Nothing gets sent until you look it over and click Publish yourself, and that's when your subscribers get the email.

If you edit a post and push again, the Substack copy gets updated too, whether it's still a draft or already published. Nobody gets emailed about updates, and the publish date stays the same.

It never deletes anything, so taking a post off your blog won't touch the Substack copy. Also, make your edits on your blog rather than in Substack, because anything you change in Substack gets overwritten the next time you push that post.

It already knows how Hugo, Jekyll, Astro and Eleventy blogs are set up. Anything else works too, as long as your posts are Markdown files with front matter. You'll just have to tell it where things are.

## Before you use it

Substack doesn't have an API for publishing, so substack-mirror logs in with your browser's session cookie and sends the same requests that Substack's own editor sends. That means a few things:

- It might break without warning if Substack changes how their editor works. If that happens, the run fails with an error and GitHub emails you. It won't leave a post half-published.
- Your cookie gives full access to your Substack account. Anyone who has it can do anything you can do on Substack, so keep it in a GitHub secret and don't commit it or paste it anywhere else. If you sign out of Substack in that browser, the cookie stops working.
- Substack hasn't approved this. Automating their internal endpoints is a gray area under their terms, and it's your account that's at risk, so use your own judgment.
- It never emails your subscribers. A post only reaches anyone's inbox when you click Publish in Substack. When it updates a post that's already published, it sends the same request as the editor's Update button, with email turned off.

This project isn't affiliated with Substack.

## Quick start

You'll need a blog with its posts as Markdown files in a GitHub repo, and a Substack publication you can post to.

### 1. Get your Substack cookie

1. Log in to [substack.com](https://substack.com) in your browser.
2. Open the developer tools with <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>I</kbd> on Windows and Linux, or <kbd>⌥</kbd>+<kbd>⌘</kbd>+<kbd>I</kbd> on a Mac. In Safari, you'll have to turn on Settings → Advanced → "Show features for web developers" first.
3. Find the cookies for substack.com:
   - **Chrome, Edge, Brave:** Application tab → Storage → Cookies → `https://substack.com`
   - **Firefox:** Storage tab → Cookies → `https://substack.com`
   - **Safari:** Storage tab → Cookies → `substack.com`
4. Click the **`substack.sid`** row and copy its full value from the panel below the table. It should start with `s%3A`. Don't copy it straight from the table, because long values get cut off there.

That's the only cookie you need.

### 2. Save the cookie as a secret

In your blog's repo on GitHub, go to **Settings → Secrets and variables → Actions → New repository secret**. Call it `SUBSTACK_COOKIE` and paste in the value.

If you have the [GitHub CLI](https://cli.github.com), you can do this from your blog's folder instead. It'll prompt you for the value, so the cookie doesn't end up in your shell history:

```bash
gh secret set SUBSTACK_COOKIE
```

### 3. Add the workflow

Create `.github/workflows/substack-mirror.yml` in your blog's repo, paste this in, and put in your own two URLs:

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

`substack-url` is your newsletter's address, the one in your address bar when you're on your newsletter's home page. That's something like `https://you.substack.com`, or your custom domain if you have one. It's not your profile page (`substack.com/@you`). You have to set this because a lot of accounts have more than one publication. Substack makes a personal one for you when you sign up, and it's often not the one you actually write in.

`blog-url` is your blog's address. It's used for the links back to your posts.

If your default branch is called `master`, change `branches: [main]` to match. Then commit the file and push it.

### 4. Make sure it works

On GitHub, go to **Actions → Substack mirror → Run workflow**, leave the slug blank, and click **Run workflow**. Once it's done, the log should say something like this:

```
Signed in to Substack as Ada; posts will go to https://you.substack.com
Hugo blog: 42 posts in content/posts; links look like https://example.com/posts/{slug}/
```

If it picked the wrong generator or folder, or the links don't look like your post URLs, take a look at [Configuration](#configuration).

### 5. Write

Push a new post. In about a minute you'll see a draft in your Substack dashboard, and the run's summary page links straight to it. Look it over, then publish it from Substack like you normally would. Your subscribers get the email when you click Publish.

After that, every edit you push to the post will update it on Substack.

If you want to mirror a post that's already on your blog without editing it, click **Run workflow** again and type in its slug. That's the last part of the post's URL, which is usually its file or folder name.

## Configuration

Everything is set through the action's inputs, in the `with:` block of the workflow.

| Input | Required | What it does |
|---|---|---|
| `cookie` | yes | Your `substack.sid` cookie, from a secret. |
| `substack-url` | yes | The publication to post to. |
| `blog-url` | yes | Your blog's address, used for links back to your posts. |
| `preset` | no | `hugo`, `jekyll`, `astro` or `eleventy`. If you leave it out, it's worked out from your repo. |
| `posts-dir` | no | The folder your Markdown posts are in. Defaults to the preset's. |
| `static-dir` | no | The folder that image paths starting with `/` point into. Defaults to the preset's. |
| `permalink` | no | Your post URL pattern, using `{slug}`, `{year}`, `{month}` and `{day}`. Defaults to the preset's. |
| `since` | no | Only mirror posts dated on or after this date (`YYYY-MM-DD`). |
| `footer` | no | By default (`true`), each post ends with "Originally published at example.com" and a link to the original. Set it to `false` to leave that out. |
| `dry-run` | no | Set it to `true` to see in the log what would happen, without changing anything on Substack. |
| `slug` | no | Mirror just this one post. The example workflow fills it in from the Run workflow form. |

### Presets

substack-mirror figures out which generator you're using by looking for one of these files in your repo. Then it assumes the same folders and URLs as that generator's official blog starter:

| Preset | Recognized by | Posts folder | Static folder | Post URLs |
|---|---|---|---|---|
| `hugo` | `hugo.toml` (`.yaml`, `.json`) or `archetypes/` | `content/posts` | `static` | `/posts/{slug}/` |
| `jekyll` | `_config.yml` | `_posts` | the repository root | `/{year}/{month}/{day}/{slug}.html` |
| `astro` | `astro.config.*` | `src/content/blog` | `public` | `/blog/{slug}/` |
| `eleventy` | `eleventy.config.*` or `.eleventy.js` | `content/blog` | `public` | `/blog/{slug}/` |

If your site is set up differently, just set whichever input doesn't match. For example, for a Hugo site with `/:year/:slug/` permalinks:

```yaml
          permalink: /{year}/{slug}/
```

An easy way to check your URL pattern is to open the first draft it creates and click the "Originally published at" link at the bottom. If it opens your post, you're good. A dry run prints the same link.

If you use some other generator, you'll need to set `posts-dir`, `static-dir` and `permalink` yourself.

### Which posts get mirrored

A post is either a `.md` or `.markdown` file in your posts folder, or a folder with an `index.md` in it (a "page bundle"). Any images the post uses get uploaded along with it, and changing any file inside a bundle counts as changing the post.

Only posts that changed in a push get mirrored. That includes old posts, so if you edit something from your archive, it'll show up on Substack as a new draft. Set `since` if you don't want that.

A post gets skipped if it has `draft: true` or `published: false`, has `substack: false`, has no title, or is dated in the future or before `since`. The log tells you why each one was skipped.

### Front matter

| Field | Used for |
|---|---|
| `title` | The Substack title. Required. |
| `description` | The Substack subtitle. |
| `date`, `pubDate` or `publishDate` | Skipping future posts, `since`, and `{year}`/`{month}`/`{day}` in links. Jekyll posts also get it from the file name. |
| `slug` | The post's address. Defaults to the file or folder name, without Jekyll's date prefix. |
| `draft: true` or `published: false` | Skips the post. |
| `substack: false` | Skips the post, so it only lives on your blog. |

The Substack post gets the same slug as your blog post, and that's how substack-mirror finds it again next time. So if you change a post's slug, the next push makes a brand new draft instead of updating the old one.

## What carries over

Most Markdown comes through fine: headings, paragraphs, bold, italic, strikethrough, links, inline code, code blocks, block quotes, bulleted and numbered lists, footnotes, horizontal rules and line breaks.

Images work too. Local images get uploaded to Substack, and image URLs are left as they are. If an image has `"title"` text, that becomes its caption.

Links starting with `/` get pointed at your blog. `#section` links also go to that section of the post on your blog, since Substack doesn't have anchors to jump to.

A few things don't carry over, and the run log will warn you about any post that uses them:

- Tables show up as plain text, because Substack doesn't support them. You can use a screenshot of the table instead.
- Shortcodes and template tags (`{{< >}}`, `{% %}`) show up as plain text. MDX files (`.mdx`) are skipped completely.
- Raw HTML like `<iframe>`, `<details>` or embed codes gets dropped.
- An image in the middle of a sentence shows up as just its alt text, so put images on their own line.

## Running it on your computer

You can also run substack-mirror from the command line. You'll need Python 3.10 or newer.

```bash
pipx install git+https://github.com/donchuru/substack-mirror
```

In your blog's folder, copy [`.env.example`](.env.example) to `.env` and fill it in. Make sure `.env` is in your `.gitignore`, since it has your cookie in it. Then run it from that folder:

```bash
substack-mirror check-auth                                 # test your cookie and settings
substack-mirror sync --slug my-first-post --dry-run        # show what would happen
substack-mirror sync --slug my-first-post                  # mirror one post
substack-mirror sync --from HEAD~1                         # mirror the posts changed in the last commit
```

Every setting works as a flag (`--blog-url`) or an environment variable (`SUBSTACK_MIRROR_BLOG_URL`). Run `substack-mirror sync --help` to see them all. The one exception is the cookie. It can only come from the environment or `.env`, never from a flag, so it stays out of your shell history.

You can do a dry run without a cookie. It works offline and shows you how each post will convert. With a cookie, it'll also tell you whether each post would create a new draft or update an existing one.

### Other CI services

If you're not using GitHub Actions, install it with pip, pass the same settings as environment variables, and run `substack-mirror sync --from <previous commit> --to <this commit>`. On GitLab CI, for example, that'd be `--from "$CI_COMMIT_BEFORE_SHA" --to "$CI_COMMIT_SHA"`.

## Keeping it running

Your cookie will expire at some point. Substack sessions usually last a long time, but they end if you sign out of Substack in that browser or if Substack resets them. The workflow checks your cookie every Monday, so when it stops working, that run fails and GitHub emails you. To fix it, just redo steps 1 and 2 of the quick start.

GitHub pauses scheduled workflows in public repos after 60 days without any activity. They'll email you when that happens, and you can turn the workflow back on from the Actions tab.

`@v1` always points to the latest 1.x release, so you get fixes automatically.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Substack rejected the cookie" | Your cookie expired, or it didn't get copied in full. Grab a fresh `substack.sid` value and update the secret. |
| "Set substack-url…" or "no publication at…" | The error message lists the publications on your account. Set `substack-url` to one of them. |
| "Couldn't tell which blog generator…" or "The posts folder … doesn't exist" | Set `preset` or `posts-dir`. |
| The "Originally published at" link goes to a 404 | Set `permalink` so it matches your site's post URLs. |
| An image is missing | Make sure the image is on its own line. Also check that the file is actually in the repo, at a path relative to the post's file (or inside `static-dir` if the path starts with `/`). |
| Nothing happened after a push | Only posts that changed get mirrored, and the run log says why each post was skipped. Also double-check the branch name under `on: push`. |
| A post showed up twice | Either its slug changed or two runs overlapped. Make sure you kept the `concurrency` block from the example workflow. |
| Some other error from Substack | Substack might have changed something on their end. Please [open an issue](https://github.com/donchuru/substack-mirror/issues) and include the run log. Errors never include your cookie, so the log is safe to share. |

## FAQ

**Why not just use Substack's import feature?**
It's a one-time manual import, so it won't update your posts when you edit them.

**Why not use Substack's official API?**
Their developer API only lets you read public profile data. There's no way to publish with it.

**Is this bad for SEO?**
Substack doesn't let you set a post's canonical URL to another site, so search engines will see two copies. The link back to your blog helps them find the original. It's also worth making sure your blog's pages declare their canonical URL, though most themes already do that.

**Will it copy over my old posts?**
Not by itself. If you want an old post on Substack, run the workflow manually with its slug and it'll show up as a draft. Just know that publishing it will email your subscribers and date the post today.

**Can it publish new posts automatically, so I don't have to click anything?**
No, and that's on purpose. You can't unsend an email, so someone should look at every post before it goes out.

**What about paid posts, sections or tags?**
New drafts are free posts for everyone, not in any section, with no tags. If you want something different, change it in Substack before you publish. Later updates only touch the title, subtitle and text, so whatever you set there stays put.

## How it works

Every time you push, substack-mirror asks git which files changed and figures out which posts they belong to. Then, for each post, it:

1. reads the front matter
2. rewrites the Markdown so it works on Substack (making links absolute, fixing local image paths and handling line breaks)
3. converts it to Substack's document format using [python-substack](https://github.com/ma2za/python-substack), uploading images as it goes
4. looks for a Substack post or draft with the same slug
5. creates a new draft if there isn't one. If there is, it saves the new version, and if the post is already published, it does what the editor's Update button does (with email turned off).

## Contributing

Issues and pull requests are welcome. To get set up:

```bash
git clone https://github.com/donchuru/substack-mirror && cd substack-mirror
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/pytest
```

All the code that talks to Substack lives in [`src/substack_mirror/substack.py`](src/substack_mirror/substack.py), so if Substack changes something, that's probably where the fix goes.

## License

[MIT](LICENSE). Built on [python-substack](https://github.com/ma2za/python-substack).
