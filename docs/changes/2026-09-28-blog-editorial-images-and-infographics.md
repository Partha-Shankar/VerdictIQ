# Change Log: 2026-09-28 — Blog Editorial Images & Visual Jurisprudence Enhancements

**Date**: September 28, 2026  
**Author / Team Lead**: Partha Shankar  
**Project**: VerdictIQ (College Major Project / Capstone Engineering System)  
**Scope**: Publication & Blog Architecture (`src/pages/blog/`, `src/pages/index.astro`, `src/layouts/Layout.astro`, `public/images/blog/`)

---

## 1. Context & Objective
The user requested adding images to the blogs. Prior to this update, blog cards on the home page (`src/pages/index.astro`) and blog index (`src/pages/blog/index.astro`) displayed generic CSS gradient blocks, while individual blog articles lacked featured banners, visual summaries, and contextual OpenGraph/JSON-LD imagery.

The objective was to elevate the VerdictIQ publication to a world-class legal technology journal standard with:
1. High-resolution, domain-tailored 16:9 editorial banners for all six canonical legal articles.
2. Responsive image rendering with smooth hover zoom effects, overlay gradient lighting, and category badge treatments.
3. Enhanced individual blog post layouts featuring hero figure containers with VerdictIQ Lab captions.
4. Custom visual diagrams and comparison cards breaking down complex legal mechanisms (e.g., Lexical vs Semantic Search, Section 138 Statutory Timeline, Court Precedent Hierarchy, and Comparative Differences between Statutes and Case Laws).
5. Comprehensive SEO and OpenGraph metadata integration passing `ogImage` and schema data through `Layout.astro` and `SEO.astro`.

---

## 2. Generated Editorial Imagery
Six bespoke 16:9 high-resolution images were generated and placed in `public/images/blog/`:

1. **`supreme-court-ai.jpg`**:
   - *Article*: *How to Find Similar Supreme Court Judgments Using AI*
   - *Subject*: Cinematic architectural photograph of the Supreme Court of India in New Delhi under clear skies, overlaid with subtle translucent neural network nodes and glowing scales of justice.
2. **`article-21-constitution.jpg`**:
   - *Article*: *Understanding Article 21: Right to Life and Personal Liberty*
   - *Subject*: Stately legal library desk featuring an open Constitution of India volume, Ashoka lion emblem, and antique bronze scales of justice in morning sunlight.
3. **`section-138-cheque.jpg`**:
   - *Article*: *What is Section 138 of the Negotiable Instruments Act?*
   - *Subject*: Classic banking cheque with fountain pen, formal demand notice parchment, bound statutes (*The Negotiable Instruments Act, 1881*), and rosewood gavel.
4. **`ai-legal-research.jpg`**:
   - *Article*: *How AI is Transforming Indian Legal Research for Advocates*
   - *Subject*: Twilight advocate chamber in New Delhi overlooking India Gate, featuring an active AI citation network graph on a laptop, SCC law reporters, and Lady Justice bronze statue.
5. **`legal-research-guide.jpg`**:
   - *Article*: *A Practical Guide to Legal Research in India: From Statutes to Precedents*
   - *Subject*: Grand classical Indian law library with dark wooden tiered stacks, green banker's desk lamp, open law digests, and magnifying glass.
6. **`case-law-vs-statute.jpg`**:
   - *Article*: *Difference Between Case Law and Statute: A Guide for Young Advocates*
   - *Subject*: Neoclassical courthouse colonnade with an antique brass balance scale weighing a sealed Parliamentary Statute scroll against an open Supreme Court Law Reporter.

---

## 3. Implementation Details

### A. Layout & SEO Architecture (`src/layouts/Layout.astro`)
- Extended `interface Props` to support `isBlogPost`, `blogPostData`, `breadcrumbItems`, `faqItems`, and `pricingTiers`.
- Forwarded props cleanly to `<SEO />` component, ensuring `ogImage`, `og:type="article"`, and Schema.org `Article` structured data include the featured image.

### B. Blog Index & Landing Page Preview (`src/pages/blog/index.astro` & `src/pages/index.astro`)
- Replaced placeholder gradient blocks with responsive `<img loading="lazy" decoding="async" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500 ease-out" />`.
- Added floating category badge directly over the image banner with backdrop blur and high contrast.
- Preserved modern non-pill rounded corners (`rounded-3xl`, `rounded-md`).

### C. Individual Blog Posts (`src/pages/blog/*.astro`)
- **`how-to-find-similar-supreme-court-judgments.astro`**:
  - Embedded `supreme-court-ai.jpg` hero figure with laboratory caption.
  - Added visual comparison infographic: *Traditional Lexical Match vs. VerdictIQ Semantic Vector Search*.
- **`understanding-article-21.astro`**:
  - Embedded `article-21-constitution.jpg` hero figure.
  - Added landmark precedent grid card (*Maneka Gandhi 1978*, *Olga Tellis 1985*, *M.C. Mehta 1987*, *K.S. Puttaswamy 2017*).
- **`what-is-section-138-ni-act.astro`**:
  - Embedded `section-138-cheque.jpg` hero figure.
  - Added 3-step mandatory statutory timeline card (Presentation within 3 months -> 30-day notice -> 15-day cure period).
- **`how-ai-is-transforming-indian-legal-research.astro`**:
  - Embedded `ai-legal-research.jpg` hero figure.
  - Added 4-layer AI Research Pipeline card (Fact Intake -> Act Mapping -> Semantic Retrieval -> Ratio Extraction).
- **`guide-to-legal-research-in-india.astro`**:
  - Embedded `legal-research-guide.jpg` hero figure.
  - Added Indian Court Hierarchy & Precedent Value card (Supreme Court Art. 141 -> High Court Art. 227 -> Subordinate Courts).
- **`difference-between-case-law-and-statute.astro`**:
  - Embedded `case-law-vs-statute.jpg` hero figure.
  - Added side-by-side comparison table card analyzing Statute vs Case Law across source, application, and form.

---

## 4. Verification & Results
- **Static Portal Build**: `npm.cmd run build` passed with 0 errors across all 24 static routes in 1.44s.
- **Asset Distribution**: Verified all 6 JPG assets copied to `dist/images/blog/` with complete resolution integrity.
