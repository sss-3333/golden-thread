import { getFeed } from "./feed";

export const revalidate = 3600;

function Relationship({ company, r }) {
  const other = r.from === company ? r.to : r.from;
  const role = r.from === company ? "customer" : "supplier";
  return (
    <li style={{ marginBottom: "0.5rem" }}>
      <strong>{other}</strong> ({role}{r.metals?.length ? `, ${r.metals.join(", ")}` : ""}):{" "}
      <em>“{r.quote}”</em> <a href={r.link}>Filing</a>
    </li>
  );
}

export default async function Page() {
  const { feed, stale } = await getFeed();
  return (
    <main>
      <p style={{ color: "#666", fontSize: "0.9rem" }}>Example site reading the Golden Thread feed.</p>
      <h1>Precious metals news</h1>
      {!feed && <p>News is unavailable right now.</p>}
      {feed && stale && <p style={{ fontSize: "0.85rem", color: "#a15c00" }}>Showing the last saved update.</p>}
      {feed?.events.map((e) => {
        const links = feed.relationships.filter((r) => r.from === e.company || r.to === e.company);
        return (
          <article key={e.link + e.date} style={{ borderTop: "1px solid #ddd", padding: "1rem 0" }}>
            <div style={{ fontSize: "0.85rem", color: "#666" }}>{e.date} · {e.company}</div>
            <p style={{ margin: "0.4rem 0" }}>{e.summary}</p>
            <blockquote style={{ margin: "0.4rem 0", fontStyle: "italic" }}>“{e.quote}”</blockquote>
            <a href={e.link}>Read the filing</a>
            {links.length > 0 && (
              <details style={{ marginTop: "0.6rem" }}>
                <summary>{e.company}'s supply chain ({links.length})</summary>
                <ul>{links.map((r, i) => <Relationship key={i} company={e.company} r={r} />)}</ul>
              </details>
            )}
          </article>
        );
      })}
    </main>
  );
}
