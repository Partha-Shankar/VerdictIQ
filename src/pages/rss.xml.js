import { COLUMNS } from '../data/columns';

/** RSS feed of VerdictIQ Columns (metadata from src/data/columns.ts). */
export async function GET(context) {
  const site = context.site || 'https://verdictiq-portal.pages.dev/';
  const itemsXml = COLUMNS.map((post) => {
    const link = new URL(`/blog/${post.slug}`, site).href;
    return `
    <item>
      <title><![CDATA[${post.title}]]></title>
      <description><![CDATA[${post.description}]]></description>
      <link>${link}</link>
      <guid>${link}</guid>
      <pubDate>${new Date(post.date).toUTCString()}</pubDate>
    </item>`;
  }).join('');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>VerdictIQ Columns</title>
    <description>Notes from the research desk: finding, reading and arguing Indian law.</description>
    <link>${site}</link>
    <atom:link href="${new URL('/rss.xml', site).href}" rel="self" type="application/rss+xml"/>
    ${itemsXml}
  </channel>
</rss>`;

  return new Response(xml, { headers: { 'Content-Type': 'application/xml; charset=utf-8' } });
}
