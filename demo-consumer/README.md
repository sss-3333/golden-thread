# Demo consumer

An example of another site using the Golden Thread feed. It's a single Next.js page that shows the latest precious metals news. Under each event it lists that company's supply chain links, each with the supporting quote and a link to the filing.

- **Server-side, cached:** the page fetches `https://goldenthreadfeed.blob.core.windows.net/feed/v1/metals/latest.json` on the server and revalidates it at most once an hour, so visitors never call the feed directly.
- **Fallback:** each good copy is saved to `.feed-cache/`. If the feed can't be reached, the page shows that copy with a "Showing the last saved update" note; with no saved copy it shows "News is unavailable right now."

## Run it

```bash
npm install
npm run dev
```

Then open http://localhost:3000. To try the fallback, set `FEED_URL` to a wrong address, for example `FEED_URL=https://goldenthreadfeed.blob.core.windows.net/feed/v1/nope.json npm run dev`.
