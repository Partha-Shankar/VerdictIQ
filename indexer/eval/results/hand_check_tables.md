Collection `sc_judgments_v1`: 40691 points, 10190 cases, years 1985-2025.

**Provision-proxy queries** (n=28)

| Mode | Precision@5 | MRR@10 | Recall-proxy@10 | raw Recall@10 | median latency (ms) | p95 latency (ms) |
|---|---|---|---|---|---|---|
| bm25 | 0.836 | 0.911 | 0.852 | 0.069 | 131.9 | 143.2 |
| dense | 0.821 | 0.946 | 0.795 | 0.065 | 127.4 | 134.9 |
| hybrid | 0.886 | 0.935 | 0.827 | 0.067 | 129.5 | 141.2 |

**Text-proxy queries (Land Acquisition / Motor Vehicles / Specific Relief)** (n=3)

| Mode | Precision@5 | MRR@10 | Recall-proxy@10 | raw Recall@10 | median latency (ms) | p95 latency (ms) |
|---|---|---|---|---|---|---|
| bm25 | 0.800 | 0.833 | 0.800 | 0.019 | 131.9 | 143.2 |
| dense | 0.867 | 0.778 | 0.800 | 0.019 | 127.4 | 134.9 |
| hybrid | 0.800 | 0.778 | 0.833 | 0.020 | 129.5 | 141.2 |

**All queries** (n=31)

| Mode | Precision@5 | MRR@10 | Recall-proxy@10 | raw Recall@10 | median latency (ms) | p95 latency (ms) |
|---|---|---|---|---|---|---|
| bm25 | 0.832 | 0.903 | 0.847 | 0.064 | 131.9 | 143.2 |
| dense | 0.826 | 0.930 | 0.796 | 0.061 | 127.4 | 134.9 |
| hybrid | 0.877 | 0.919 | 0.828 | 0.062 | 129.5 | 141.2 |

**Per domain (P@5 / MRR@10, all three modes)**

| Domain | n | BM25 | Dense | Hybrid |
|---|---|---|---|---|
| arbitration | 2 | 1.000 / 1.000 | 0.900 / 1.000 | 1.000 / 1.000 |
| bail | 4 | 0.750 / 0.875 | 0.800 / 0.750 | 0.800 / 0.833 |
| cheque | 2 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| constitutional_writs | 4 | 0.700 / 0.833 | 0.550 / 0.875 | 0.700 / 0.833 |
| contract | 1 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| criminal_procedure | 1 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| dowry | 2 | 0.900 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| evidence | 1 | 0.200 / 0.333 | 0.600 / 1.000 | 0.600 / 0.500 |
| fraud | 2 | 0.500 / 0.667 | 0.700 / 1.000 | 0.700 / 1.000 |
| homicide | 2 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| land_acquisition | 1 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| limitation | 1 | 1.000 / 1.000 | 0.800 / 1.000 | 1.000 / 1.000 |
| maintenance | 1 | 1.000 / 1.000 | 0.600 / 1.000 | 1.000 / 1.000 |
| motor_accident | 1 | 0.400 / 0.500 | 0.600 / 0.333 | 0.400 / 0.333 |
| quashing | 2 | 0.800 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| service | 2 | 1.000 / 1.000 | 0.800 / 1.000 | 0.900 / 1.000 |
| sexual_offences | 2 | 1.000 / 1.000 | 0.900 / 1.000 | 1.000 / 1.000 |

**Per query (P@5 for bm25 / dense / hybrid; R = relevant cases in the index)**

| Query | Domain | Label | R | BM25 | Dense | Hybrid | Landmark rank (bm25/dense/hybrid) |
|---|---|---|---|---|---|---|---|
| ab_498a | bail | ipc:498a,crpc:438 | 398 | 1.000 | 1.000 | 1.000 | 7 / 9 / 9 |
| ab_duration | bail | crpc:438 | 90 | 1.000 | 1.000 | 1.000 | 2 / 10 / 3 |
| bail_undertrial | bail | crpc:439,crpc:437 | 101 | 0.600 | 0.800 | 0.600 | - / - / - |
| bail_cancel | bail | crpc:439,crpc:437 | 101 | 0.400 | 0.400 | 0.600 |  |
| quash_civil | quashing | crpc:482 | 585 | 1.000 | 1.000 | 1.000 | - / - / - |
| quash_settlement | quashing | crpc:482 | 585 | 0.600 | 1.000 | 1.000 |  |
| ni138_presumption | cheque | ni_act:138,ni_act:139 | 213 | 1.000 | 1.000 | 1.000 | - / - / - |
| ni138_director | cheque | ni_act:138,ni_act:141 | 216 | 1.000 | 1.000 | 1.000 |  |
| murder_circumstantial | homicide | ipc:302 | 1392 | 1.000 | 1.000 | 1.000 |  |
| murder_vs_304 | homicide | ipc:302,ipc:304 | 1461 | 1.000 | 1.000 | 1.000 |  |
| dowry_death | dowry | ipc:304b,iea:113b | 162 | 0.800 | 1.000 | 1.000 |  |
| abetment_suicide | dowry | ipc:306,iea:113a | 119 | 1.000 | 1.000 | 1.000 |  |
| rape_sole_testimony | sexual_offences | ipc:376 | 170 | 1.000 | 0.800 | 1.000 |  |
| rape_false_promise | sexual_offences | ipc:376 | 170 | 1.000 | 1.000 | 1.000 |  |
| cheating_inception | fraud | ipc:420,ipc:415 | 274 | 0.200 | 1.000 | 0.600 |  |
| cbt_bank | fraud | ipc:409,ipc:406 | 224 | 0.800 | 0.400 | 0.800 |  |
| custodial_death | constitutional_writs | constitution:21,constitution:32 | 1338 | 0.800 | 0.600 | 0.800 |  |
| privacy | constitutional_writs | constitution:21 | 539 | 1.000 | 0.800 | 1.000 | 1 / 1 / 1 |
| preventive_detention | constitutional_writs | constitution:22,constitution:21 | 615 | 0.600 | 0.600 | 0.600 |  |
| fir_registration | criminal_procedure | crpc:154 | 72 | 1.000 | 1.000 | 1.000 | 2 / 1 / 1 |
| adultery | constitutional_writs | ipc:497 | 3 | 0.400 | 0.200 | 0.400 | - / - / - |
| service_dismissal | service | constitution:311 | 199 | 1.000 | 0.600 | 0.800 |  |
| service_promotion | service | constitution:16 | 622 | 1.000 | 1.000 | 1.000 |  |
| land_acq | land_acquisition | text: land\s+acquisition\s+act | 742 | 1.000 | 1.000 | 1.000 |  |
| motor_accident | motor_accident | text: motor\s+vehicles\s+act | 391 | 0.400 | 0.600 | 0.400 |  |
| specific_performance | contract | text: specific\s+performance | 303 | 1.000 | 1.000 | 1.000 |  |
| arb_34 | arbitration | arbitration_act:34,arbitration_act:37 | 182 | 1.000 | 1.000 | 1.000 |  |
| arb_11 | arbitration | arbitration_act:11 | 145 | 1.000 | 0.800 | 1.000 |  |
| condonation | limitation | limitation_act:5 | 135 | 1.000 | 0.800 | 1.000 |  |
| maintenance_125 | maintenance | crpc:125 | 90 | 1.000 | 0.600 | 1.000 |  |
| dying_declaration | evidence | iea:32 | 71 | 0.200 | 0.600 | 0.600 |  |

Query embedding latency (local CPU): dense median 17.1 ms, sparse median 0.1 ms.

**Landmark coverage**

| Landmark | In index | Index hits (case_id, year, title) | In source metadata 1985-2025 |
|---|---|---|---|
| Arnesh Kumar v. State of Bihar | yes | 2014_INSC_463 (2014) ARNESH KUMAR versus STATE OF BIHAR & ANR. | ARNESH KUMAR versus STATE OF BIHAR & ANR. (02-07-2014) |
| Sushila Aggarwal v. State (NCT of Delhi) | yes | 2020_INSC_106 (2020) SUSHILA AGGARWAL AND OTHERS versus STATE (NCT OF DELHI) AND ANOTHER | SUSHILA AGGARWAL & ORS. versus STATE (NCT OF DELHI) & ANR. (15-05-2018); SUSHILA AGGARWAL AND OTHERS versus STATE (NCT OF DELHI) AND ANOTHER (29-01-2020) |
| Satender Kumar Antil v. CBI | yes | 2022_INSC_690 (2022) SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION & ANR. | SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION & ANR. (11-07-2022); SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION AND ANR. (13-02-2024); SATENDER KUMAR ANTIL versus CENTRAL BUREAU OF INVESTIGATION & ANR. (16-07-2025) |
| Lalita Kumari v. Govt. of U.P. | yes | 2012_INSC_108 (2012) LALITA KUMARI versus GOVERNMENT OF U.P. & OTHERS; 2013_INSC_748 (2013) LALITA KUMARI versus GOVT. OF U.P. AND ORS. | LALITA KUMARI versus GOVERNMENT OF U.P. & OTHERS (27-02-2012); LALITA KUMARI versus GOVT. OF U.P. AND ORS. (12-11-2013) |
| Rangappa v. Sri Mohan | no | - | RANGAPPA versus SRI MOHAN (07-05-2010) |
| Joseph Shine v. Union of India | no | - | JOSEPH SHINE versus UNION OF INDIA (27-09-2018); JOSEPH SHINE versus UNION OF INDIA (31-01-2023) |
| K.S. Puttaswamy v. Union of India (privacy) | yes | 2015_INSC_559 (2015) JUSTICE K.S. PUTTASWAMY (RETD.) &ANOTHER versus UNION OF INDIA & OTHERS; 2017_INSC_801 (2017) JUSTICE K S PUTTASWAMY (RETD.), AND ANR. versus UNION OF INDIA AND ORS.; 2018_INSC_880 (2018) JUSTICE K. S. PUTTASWAMY (RETD.) versus UNION OF INDIA & ORS. | JUSTICE K.S. PUTTASWAMY (RETD.) &ANOTHER versus UNION OF INDIA & OTHERS (11-08-2015); JUSTICE K S PUTTASWAMY (RETD.), AND ANR.  versus UNION OF INDIA AND ORS. (24-08-2017); JUSTICE K. S. PUTTASWAMY (RETD.) versus UNION OF INDIA & ORS. (26-09-2018); BEGHAR FOUNDATION THROUGH ITS SECRETARY AND ANR. versus JUSTICE K.S. PUTTASWAMY (RETD.) AND ORS. (11-01-2021) |
| State of Haryana v. Bhajan Lal | yes | 1990_INSC_363 (1990) STATE OF HARYANA AND ORS versus CH. BHAJAN LAL AND ORS.; 1992_INSC_357 (1992) STATE OF HARYANA AND ORS. ETC. ETC. versus CH. BHAJAN LAL AND ANOTHER ETC. ETC. | STATE OF HARYANA AND ORS versus CH. BHAJAN LAL AND ORS. (21-11-1990); STATE OF HARYANA AND ORS. ETC. ETC. versus CH. BHAJAN LAL AND ANOTHER ETC. ETC. (18-12-1992) |
| Maneka Gandhi v. Union of India (1978, control: before corpus range) | no | - | not found |
