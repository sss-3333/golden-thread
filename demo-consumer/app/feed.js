import { mkdir, readFile, writeFile } from "node:fs/promises";

const FEED_URL = process.env.FEED_URL || "https://goldenthreadfeed.blob.core.windows.net/feed/v1/metals/latest.json";
const SAVED = ".feed-cache/metals.json";

// Fetch on the server, cached for an hour. If the feed can't be reached, fall back to the last good copy.
export async function getFeed() {
  try {
    const response = await fetch(FEED_URL, { next: { revalidate: 3600 } });
    if (!response.ok) throw new Error(`feed returned ${response.status}`);
    const feed = await response.json();
    if (feed.schema_version !== 1) throw new Error(`unexpected schema_version ${feed.schema_version}`);
    await mkdir(".feed-cache", { recursive: true });
    await writeFile(SAVED, JSON.stringify(feed));
    return { feed, stale: false };
  } catch (error) {
    console.error("Feed unavailable:", error.message);
    try {
      return { feed: JSON.parse(await readFile(SAVED, "utf8")), stale: true };
    } catch {
      return { feed: null, stale: true };
    }
  }
}
