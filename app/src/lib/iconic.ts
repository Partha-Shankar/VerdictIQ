/** A few iconic Supreme Court judgments for the dashboard's "From the archive" note (mirrors the portal archive). */
export interface IconicNote { name: string; year: number; citation: string; held: string }

export const ICONIC_NOTES: IconicNote[] = [
  { name: 'Kesavananda Bharati v. State of Kerala', year: 1973, citation: '(1973) 4 SCC 225', held: 'Parliament may amend any part of the Constitution, but not so as to destroy its basic structure.' },
  { name: 'Maneka Gandhi v. Union of India', year: 1978, citation: '(1978) 1 SCC 248', held: 'A procedure that takes away personal liberty must be fair, just and reasonable.' },
  { name: 'Olga Tellis v. Bombay Municipal Corporation', year: 1985, citation: '(1985) 3 SCC 545', held: 'The right to livelihood is part of the right to life under Article 21.' },
  { name: 'D.K. Basu v. State of West Bengal', year: 1996, citation: '(1997) 1 SCC 416', held: 'Binding requirements for every arrest and detention, to prevent custodial violence.' },
  { name: 'Vishaka v. State of Rajasthan', year: 1997, citation: '(1997) 6 SCC 241', held: 'Binding guidelines against sexual harassment at the workplace until Parliament legislated.' },
  { name: 'Lalita Kumari v. Government of Uttar Pradesh', year: 2013, citation: '(2014) 2 SCC 1', held: 'An FIR must be registered when the information discloses a cognizable offence.' },
  { name: 'Arnesh Kumar v. State of Bihar', year: 2014, citation: '(2014) 8 SCC 273', held: 'No automatic arrest for offences punishable with up to seven years.' },
  { name: 'Justice K.S. Puttaswamy (Retd.) v. Union of India', year: 2017, citation: '(2017) 10 SCC 1', held: 'Privacy is a fundamental right protected by Part III of the Constitution.' },
  { name: 'Sushila Aggarwal v. State (NCT of Delhi)', year: 2020, citation: '(2020) 5 SCC 1', held: 'Anticipatory bail need not be limited to a fixed period.' },
  { name: 'Satender Kumar Antil v. Central Bureau of Investigation', year: 2022, citation: '(2022) 10 SCC 51', held: 'Guidelines on bail, restating that bail is the rule.' },
];

/** The same note all day, a different one tomorrow. */
export function noteOfTheDay(date = new Date()): IconicNote {
  const day = Math.floor(date.getTime() / 86_400_000);
  return ICONIC_NOTES[day % ICONIC_NOTES.length];
}
