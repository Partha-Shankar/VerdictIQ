export async function GET(context) {
  const blogPosts = [
    {
      title: 'How to Find Similar Supreme Court Judgments Using AI',
      description: 'Traditional keyword searching often misses key precedents due to synonym issues. Learn how semantic search matches case facts and legal principles directly.',
      pubDate: new Date('July 12, 2026'),
      link: '/blog/how-to-find-similar-supreme-court-judgments',
    },
    {
      title: 'Understanding Article 21: Right to Life and Personal Liberty',
      description: 'An in-depth analysis of how courts expand Article 21 of the Indian Constitution, and how to research related landmark judgments effectively.',
      pubDate: new Date('July 8, 2026'),
      link: '/blog/understanding-article-21',
    },
    {
      title: 'What is Section 138 of the Negotiable Instruments Act?',
      description: 'Dishonour of cheque is one of the most common litigations in India. Read our comprehensive guide on essential ingredients and defense precedents.',
      pubDate: new Date('July 4, 2026'),
      link: '/blog/what-is-section-138-ni-act',
    },
    {
      title: 'How AI is Transforming Indian Legal Research for Advocates',
      description: 'How junior advocates and independent practitioners are leveraging local Large Language Models to level the playing field against large law firms.',
      pubDate: new Date('June 28, 2026'),
      link: '/blog/how-ai-is-transforming-indian-legal-research',
    },
    {
      title: 'A Practical Guide to Legal Research in India',
      description: 'Step-by-step methodology for young lawyers to navigate central statutes, state amendments, High Court rules, and binding precedents.',
      pubDate: new Date('June 20, 2026'),
      link: '/blog/guide-to-legal-research-in-india',
    },
    {
      title: 'Difference Between Case Law and Statute: A Guide',
      description: 'Understanding the hierarchy of laws, how precedent binding values operate under Article 141, and when statutory law overrides case precedents.',
      pubDate: new Date('June 12, 2026'),
      link: '/blog/difference-between-case-law-and-statute',
    }
  ];

  const itemsXml = blogPosts.map(post => `
    <item>
      <title><![CDATA[${post.title}]]></title>
      <description><![CDATA[${post.description}]]></description>
      <link>${new URL(post.link, context.site || 'https://verdictiq-portal.pages.dev').href}</link>
      <guid>${new URL(post.link, context.site || 'https://verdictiq-portal.pages.dev').href}</guid>
      <pubDate>${post.pubDate.toUTCString()}</pubDate>
    </item>
  `).join('');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>VerdictIQ Blog</title>
    <description>AI-powered legal research and precedent retrieval assistant for Indian law.</description>
    <link>${context.site || 'https://verdictiq-portal.pages.dev/'}</link>
    <atom:link href="${new URL('/rss.xml', context.site || 'https://verdictiq-portal.pages.dev/').href}" rel="self" type="application/rss+xml"/>
    ${itemsXml}
  </channel>
</rss>`;

  return new Response(xml, {
    headers: {
      'Content-Type': 'application/xml; charset=utf-8'
    }
  });
}
