/** Columns (blog posts): metadata for the index, article headers and RSS. Bodies live in src/pages/blog/<slug>.astro. */
export interface Column { slug: string; title: string; short: string; section: string; read: string; date: string; description: string; image: string; alt: string; caption: string; }

export const COLUMNS: Column[] = [
  {
    "slug": "how-to-find-similar-supreme-court-judgments",
    "title": "How to Find Similar Supreme Court Judgments Using AI",
    "short": "Similar Judgments",
    "section": "Judgments",
    "read": "6 min read",
    "date": "2026-07-12",
    "description": "Discover how semantic AI search helps Indian advocates find similar Supreme Court judgments based on facts rather than rigid keywords.",
    "image": "/images/blog/supreme-court-ai.jpg",
    "alt": "Supreme Court of India with artificial intelligence precedent retrieval overlay",
    "caption": "Supreme Court of India"
  },
  {
    "slug": "understanding-article-21",
    "title": "Understanding Article 21: Right to Life and Personal Liberty",
    "short": "Article 21",
    "section": "Constitution",
    "read": "8 min read",
    "date": "2026-07-08",
    "description": "Explore the judicial expansions of Article 21 of the Indian Constitution, from Maneka Gandhi to K.S. Puttaswamy, and learn how to research landmark rulings.",
    "image": "/images/blog/article-21-constitution.jpg",
    "alt": "Majestic Constitution of India book with scales of justice in a stately library",
    "caption": "The Constitution of India — Preamble & Fundamental Rights"
  },
  {
    "slug": "what-is-section-138-ni-act",
    "title": "What is Section 138 of the Negotiable Instruments Act? A Comprehensive Guide",
    "short": "Section 138 NI Act",
    "section": "Acts",
    "read": "5 min read",
    "date": "2026-07-04",
    "description": "Learn about the essential ingredients of Cheque Bounce litigation under Section 138 of the NI Act and key Supreme Court precedents.",
    "image": "/images/blog/section-138-cheque.jpg",
    "alt": "Negotiable Instruments Act, bank cheque, legal notice and gavel",
    "caption": "Negotiable Instruments Act, 1881 — Section 138 Criminal Liability"
  },
  {
    "slug": "how-ai-is-transforming-indian-legal-research",
    "title": "How AI is Transforming Indian Legal Research for Independent Advocates",
    "short": "AI Legal Research",
    "section": "AI",
    "read": "7 min read",
    "date": "2026-06-28",
    "description": "How semantic search and careful use of language models are levelling the playing field for junior lawyers and independent advocates in India.",
    "image": "/images/blog/ai-legal-research.jpg",
    "alt": "Modern legal workspace with AI knowledge graph and Indian case law",
    "caption": "High Court & Supreme Court Research"
  },
  {
    "slug": "guide-to-legal-research-in-india",
    "title": "A Practical Guide to Legal Research in India: From Statutes to Precedents",
    "short": "Legal Research Guide",
    "section": "Legal Research",
    "read": "9 min read",
    "date": "2026-06-20",
    "description": "Master legal research in India with this practical guide for young advocates. Learn how to verify central statutes, state amendments, and court binding values.",
    "image": "/images/blog/legal-research-guide.jpg",
    "alt": "Classical Indian law library with scholar advocate researching law digests",
    "caption": "Classical Jurisprudential Library — AIR, SCC & Statutory Digests"
  },
  {
    "slug": "difference-between-case-law-and-statute",
    "title": "Difference Between Case Law and Statute: A Guide for Young Advocates",
    "short": "Case Law vs. Statute",
    "section": "Indian Laws",
    "read": "5 min read",
    "date": "2026-06-12",
    "description": "Learn about the key differences between statutes passed by legislature and case laws declared by courts in India, and how they interact in advocacy.",
    "image": "/images/blog/case-law-vs-statute.jpg",
    "alt": "Antique scales of justice balancing parliamentary statute against judicial case reporter",
    "caption": "Parliamentary Enactments vs. Judicial Precedents — Jurisprudential Scales"
  }
];
