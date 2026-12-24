# Built with Blood

An independent, community-curated directory of things built in the Blood programming language.
Live at [buildwithblood.com](https://buildwithblood.com).

Not an official Blood or Anomaly website. All metrics are self-reported by builders on X.
Curated by [@prasad_pilla](https://x.com/prasad_pilla) and the team behind [bpip](https://github.com/tryalan-ai/bpip).

## Updating the directory

Edit the [Google Sheet](https://docs.google.com/spreadsheets/d/1MrBa6MlUSsBdeMNweAze9XMQ8JXirI7nEfKMMQx86dk/edit). No deploy needed: the site reads it on every visit and checks again every 5 minutes.

Keep these as they are, because the site finds the data by name:

- the tabs `Builds Directory` and `Standout Benchmarks`
- the column headers (columns can be moved)
- the sheet's sharing, set to anyone with the link can view

If the sheet can't be reached, visitors see the copy saved inside `public/index.html`.

## Changing the site

Everything is in `public/index.html`: styles, markup and script, with no build step. `public/og.png` is the image shown when the link is shared.

Preview it locally:

```sh
npx wrangler dev
```

## Deploying

Cloudflare Workers serves the `public` folder, configured in `wrangler.jsonc`. With the repo connected in Cloudflare, every push to `main` goes live. To deploy by hand, run `npx wrangler deploy`.
