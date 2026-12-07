# Chirp website

Live at <https://chirp-mic.pages.dev>. A static site on Cloudflare Pages (project `chirp-mic`), uploaded directly with
Cloudflare's `wrangler` tool.
Nothing publishes by itself: pushing to GitHub does not change the site.

## Update it

From the repository's top folder:

```powershell
powershell -ExecutionPolicy Bypass -File website\deploy.ps1
```

It builds `website/dist/`, checks it for names, email addresses and home-folder paths, and uploads it. If Cloudflare
asks for a sign-in:

```powershell
npx --yes wrangler@latest login
```

To look at it first without uploading:

```powershell
python website\build.py
```

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory website\dist
```

A new release needs no update: the site links to whatever GitHub marks as the **latest** release.

## Where the content comes from

| On the site | Edit |
|---|---|
| Front page | `src/index.html` |
| Build guide page | `../docs/build-guide.md` (the build script converts it) |
| Exploded view, app screenshot, wiring diagram | their places in `../cad` and `../docs` |
| Picture of the closed handheld | `render_handheld.py` draws `src/img/handheld.png` from the CAD model |
| Download and source code links | `REPO_URL` in `build.py`; the file list under them is in `src/index.html` |

The build stops, rather than publishing something wrong, if a sentence it rewrites in the build guide has changed,
a link leads nowhere, or the privacy check finds something. The only allowed uses of the account name are the links
to the repository and its latest release.
