/**
 * Iconic judgments of the Supreme Court of India — the portal's "archive".
 *
 * Each entry is a short orientation note, not a substitute for the judgment. Citations are the
 * standard SCC reports; bench strength is given only where it is part of how the case is known.
 * Keep summaries conservative: what the Court held, in one sentence, nothing more.
 */
export type Area = 'Constitution' | 'Liberty' | 'Equality' | 'Criminal law' | 'Environment' | 'Commercial';

export interface IconicJudgment {
  slug: string;
  name: string;
  short: string;
  year: number;
  citation: string;
  bench?: string;
  area: Area;
  held: string;
  why: string;
}

export const AREAS: Area[] = ['Constitution', 'Liberty', 'Equality', 'Criminal law', 'Environment', 'Commercial'];

export const ICONIC: IconicJudgment[] = [
  {
    slug: 'kesavananda-bharati', name: 'Kesavananda Bharati v. State of Kerala', short: 'Kesavananda Bharati', year: 1973,
    citation: '(1973) 4 SCC 225', bench: '13 judges', area: 'Constitution',
    held: 'Parliament may amend any part of the Constitution, but not so as to destroy its basic structure.',
    why: 'The basic-structure doctrine still governs every constitutional amendment.',
  },
  {
    slug: 'maneka-gandhi', name: 'Maneka Gandhi v. Union of India', short: 'Maneka Gandhi', year: 1978,
    citation: '(1978) 1 SCC 248', bench: '7 judges', area: 'Liberty',
    held: 'A procedure that takes away personal liberty must be fair, just and reasonable; Articles 14, 19 and 21 are read together.',
    why: 'It turned Article 21 from a formality into a guarantee.',
  },
  {
    slug: 'hussainara-khatoon', name: 'Hussainara Khatoon v. Home Secretary, State of Bihar', short: 'Hussainara Khatoon', year: 1979,
    citation: '(1980) 1 SCC 81', area: 'Liberty',
    held: 'A speedy trial is part of the right to life and liberty under Article 21.',
    why: 'It exposed undertrials held in jail for longer than the maximum sentence for their offence.',
  },
  {
    slug: 'gurbaksh-singh-sibbia', name: 'Gurbaksh Singh Sibbia v. State of Punjab', short: 'Sibbia', year: 1980,
    citation: '(1980) 2 SCC 565', bench: '5 judges', area: 'Criminal law',
    held: 'The power to grant anticipatory bail is wide, and courts should not read into it conditions the legislature did not impose.',
    why: 'The starting point for every anticipatory-bail argument since.',
  },
  {
    slug: 'bachan-singh', name: 'Bachan Singh v. State of Punjab', short: 'Bachan Singh', year: 1980,
    citation: '(1980) 2 SCC 684', bench: '5 judges', area: 'Criminal law',
    held: 'The death penalty is constitutional, but only for the “rarest of rare” cases.',
    why: 'The test every capital sentence is still measured against.',
  },
  {
    slug: 'minerva-mills', name: 'Minerva Mills Ltd. v. Union of India', short: 'Minerva Mills', year: 1980,
    citation: '(1980) 3 SCC 625', bench: '5 judges', area: 'Constitution',
    held: 'A limited amending power is itself part of the basic structure; clauses of the 42nd Amendment that excluded judicial review were struck down.',
    why: 'It protected judicial review and the balance between rights and directive principles.',
  },
  {
    slug: 'olga-tellis', name: 'Olga Tellis v. Bombay Municipal Corporation', short: 'Olga Tellis', year: 1985,
    citation: '(1985) 3 SCC 545', bench: '5 judges', area: 'Liberty',
    held: 'The right to livelihood is part of the right to life under Article 21; eviction must follow a fair procedure.',
    why: 'It brought economic survival within the protection of Article 21.',
  },
  {
    slug: 'mc-mehta-oleum', name: 'M.C. Mehta v. Union of India (Oleum gas leak)', short: 'M.C. Mehta', year: 1986,
    citation: '(1987) 1 SCC 395', area: 'Environment',
    held: 'An enterprise engaged in a hazardous activity is absolutely liable for the harm it causes, without the usual exceptions.',
    why: 'Absolute liability became the Indian rule for industrial disasters.',
  },
  {
    slug: 'indra-sawhney', name: 'Indra Sawhney v. Union of India', short: 'Indra Sawhney', year: 1992,
    citation: '1992 Supp (3) SCC 217', bench: '9 judges', area: 'Equality',
    held: 'Upheld reservation for backward classes, excluded the “creamy layer”, and held that reservations should not exceed 50% save in extraordinary situations.',
    why: 'The framework for reservation law for three decades.',
  },
  {
    slug: 'sr-bommai', name: 'S.R. Bommai v. Union of India', short: 'S.R. Bommai', year: 1994,
    citation: '(1994) 3 SCC 1', bench: '9 judges', area: 'Constitution',
    held: 'A proclamation of President’s Rule under Article 356 is open to judicial review; secularism is part of the basic structure.',
    why: 'It shielded elected state governments from arbitrary dismissal.',
  },
  {
    slug: 'dk-basu', name: 'D.K. Basu v. State of West Bengal', short: 'D.K. Basu', year: 1996,
    citation: '(1997) 1 SCC 416', area: 'Liberty',
    held: 'Laid down binding requirements for every arrest and detention to prevent custodial violence.',
    why: 'Many of its safeguards were later written into the Code of Criminal Procedure.',
  },
  {
    slug: 'vishaka', name: 'Vishaka v. State of Rajasthan', short: 'Vishaka', year: 1997,
    citation: '(1997) 6 SCC 241', area: 'Equality',
    held: 'Framed binding guidelines against sexual harassment at the workplace until Parliament legislated.',
    why: 'Parliament enacted the POSH Act on its foundation in 2013.',
  },
  {
    slug: 'rangappa', name: 'Rangappa v. Sri Mohan', short: 'Rangappa', year: 2010,
    citation: '(2010) 11 SCC 441', area: 'Commercial',
    held: 'The presumption under Section 139 of the NI Act includes a legally enforceable debt; the accused may rebut it on a preponderance of probabilities.',
    why: 'A standard authority in cheque-dishonour trials.',
  },
  {
    slug: 'lalita-kumari', name: 'Lalita Kumari v. Government of Uttar Pradesh', short: 'Lalita Kumari', year: 2013,
    citation: '(2014) 2 SCC 1', bench: '5 judges', area: 'Criminal law',
    held: 'Registering an FIR is mandatory when the information discloses a cognizable offence; a preliminary inquiry is allowed only in limited categories.',
    why: 'It settled when police can — and cannot — refuse an FIR.',
  },
  {
    slug: 'arnesh-kumar', name: 'Arnesh Kumar v. State of Bihar', short: 'Arnesh Kumar', year: 2014,
    citation: '(2014) 8 SCC 273', area: 'Criminal law',
    held: 'No automatic arrest for offences punishable with up to seven years; the police must record reasons under Section 41 CrPC.',
    why: 'The leading authority against routine arrests in 498A cases.',
  },
  {
    slug: 'shreya-singhal', name: 'Shreya Singhal v. Union of India', short: 'Shreya Singhal', year: 2015,
    citation: '(2015) 5 SCC 1', area: 'Liberty',
    held: 'Struck down Section 66A of the Information Technology Act as an unconstitutional restriction on free speech.',
    why: 'The leading case on online speech in India.',
  },
  {
    slug: 'shayara-bano', name: 'Shayara Bano v. Union of India', short: 'Shayara Bano', year: 2017,
    citation: '(2017) 9 SCC 1', bench: '5 judges', area: 'Equality',
    held: 'By majority, instant triple talaq (talaq-e-biddat) was set aside.',
    why: 'A turning point for personal law and gender equality.',
  },
  {
    slug: 'puttaswamy', name: 'Justice K.S. Puttaswamy (Retd.) v. Union of India', short: 'Puttaswamy', year: 2017,
    citation: '(2017) 10 SCC 1', bench: '9 judges', area: 'Liberty',
    held: 'Privacy is a fundamental right protected by Part III of the Constitution, including Article 21.',
    why: 'The foundation of Indian data-protection and surveillance law.',
  },
  {
    slug: 'common-cause', name: 'Common Cause v. Union of India', short: 'Common Cause', year: 2018,
    citation: '(2018) 5 SCC 1', bench: '5 judges', area: 'Liberty',
    held: 'Recognised the right to die with dignity; permitted passive euthanasia and advance directives with safeguards.',
    why: 'It brought living wills into Indian law.',
  },
  {
    slug: 'navtej-johar', name: 'Navtej Singh Johar v. Union of India', short: 'Navtej Singh Johar', year: 2018,
    citation: '(2018) 10 SCC 1', bench: '5 judges', area: 'Equality',
    held: 'Section 377 IPC was read down to decriminalise consensual sexual relations between adults of the same sex.',
    why: 'Dignity and equality applied to sexual orientation.',
  },
  {
    slug: 'joseph-shine', name: 'Joseph Shine v. Union of India', short: 'Joseph Shine', year: 2018,
    citation: '(2019) 3 SCC 39', bench: '5 judges', area: 'Equality',
    held: 'Section 497 IPC (adultery) was struck down as unconstitutional.',
    why: 'It ended the treatment of a wife as her husband’s property in criminal law.',
  },
  {
    slug: 'sushila-aggarwal', name: 'Sushila Aggarwal v. State (NCT of Delhi)', short: 'Sushila Aggarwal', year: 2020,
    citation: '(2020) 5 SCC 1', bench: '5 judges', area: 'Criminal law',
    held: 'Anticipatory bail need not be limited to a fixed period; it may continue till the end of the trial.',
    why: 'It settled a long conflict on how long protection lasts.',
  },
  {
    slug: 'satender-kumar-antil', name: 'Satender Kumar Antil v. Central Bureau of Investigation', short: 'Satender Kumar Antil', year: 2022,
    citation: '(2022) 10 SCC 51', area: 'Criminal law',
    held: 'Laid down guidelines on bail, grouping offences into categories and restating that bail is the rule.',
    why: 'A standard reference on bail across the country.',
  },
];

/** Public Indian Kanoon search link for a case (exact-title search). */
export const kanoonUrl = (name: string) => `https://indiankanoon.org/search/?formInput=${encodeURIComponent(`"${name}"`)}`;
