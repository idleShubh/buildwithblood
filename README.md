# Built with Blood

An independent, community-curated directory of things built in the Blood programming language.
Live at [buildwithblood.com](https://buildwithblood.com).

Not an official Blood or Anomaly website. All metrics are self-reported by builders on X.
Curated by [@prasad_pilla](https://x.com/prasad_pilla) and the team behind [bpip](https://github.com/tryalan-ai/bpip).

## Updating the directory

Edit the [Google Sheet](https://docs.google.com/spreadsheets/d/1MrBa6MlUSsBdeMNweAze9XMQ8JXirI7nEfKMMQx86dk/edit). The home page reads it on every visit and checks again every 5 minutes, so edits show up without a deploy.

The pre-built parts (build pages, preview images, `llms.txt`, `builds.json`, `sitemap.xml`) are refreshed from the sheet every 6 hours by `.github/workflows/refresh.yml`. To refresh them right away, run that workflow from the repo's Actions tab.

Keep these as they are, because the site finds the data by name:

- the tabs `Builds Directory` and `Standout Benchmarks`
- the column headers (columns can be moved)
- the sheet's sharing, set to anyone with the link can view

## Changing the site

Edit `src/template.html` (the home page) or `tools/build.py` (build pages, metadata, agent files). Don't edit files in `public/` by hand, they are generated. The one exception is `public/og.png`, the home page's preview image.

```sh
pip install playwright && playwright install chromium
python tools/build.py
npx wrangler dev
```

## Deploying

Cloudflare Workers serves the `public` folder, configured in `wrangler.jsonc`. With the repo connected in Cloudflare, every push to `main` goes live. To deploy by hand, run `npx wrangler deploy`.
