# Error analysis

Questions: only those that need the report. Each wrong answer is assigned to exactly one category (checked top to bottom).

## dense_fixed  (n = 467, correct = 75 (16.1%), wrong = 392)

| Category | Count | % of wrong answers | % of all questions |
| --- | --- | --- | --- |
| Arithmetic slip (own formula was right) | 53 | 13.5 | 11.3 |
| Retrieval miss (no gold line in context) | 171 | 43.6 | 36.6 |
| Partial evidence (some gold lines missing) | 43 | 11.0 | 9.2 |
| Evidence complete, answer wrong | 125 | 31.9 | 26.8 |

## two_stage_fixed  (n = 467, correct = 102 (21.8%), wrong = 365)

| Category | Count | % of wrong answers | % of all questions |
| --- | --- | --- | --- |
| Arithmetic slip (own formula was right) | 65 | 17.8 | 13.9 |
| Retrieval miss (no gold line in context) | 109 | 29.9 | 23.3 |
| Partial evidence (some gold lines missing) | 36 | 9.9 | 7.7 |
| Evidence complete, answer wrong | 155 | 42.5 | 33.2 |

## two_stage_fixed_ctx  (n = 467, correct = 129 (27.6%), wrong = 338)

| Category | Count | % of wrong answers | % of all questions |
| --- | --- | --- | --- |
| Arithmetic slip (own formula was right) | 86 | 25.4 | 18.4 |
| Retrieval miss (no gold line in context) | 41 | 12.1 | 8.8 |
| Partial evidence (some gold lines missing) | 34 | 10.1 | 7.3 |
| Evidence complete, answer wrong | 177 | 52.4 | 37.9 |

## two_stage_structure  (n = 467, correct = 92 (19.7%), wrong = 375)

| Category | Count | % of wrong answers | % of all questions |
| --- | --- | --- | --- |
| No parsable answer | 1 | 0.3 | 0.2 |
| Arithmetic slip (own formula was right) | 56 | 14.9 | 12.0 |
| Retrieval miss (no gold line in context) | 92 | 24.5 | 19.7 |
| Partial evidence (some gold lines missing) | 90 | 24.0 | 19.3 |
| Wrong source (figure from another report) | 29 | 7.7 | 6.2 |
| Wrong formula (right figures, wrong operation) | 39 | 10.4 | 8.4 |
| Wrong figures picked from complete evidence | 68 | 18.1 | 14.6 |

## two_stage_structure_ctx  (n = 467, correct = 123 (26.3%), wrong = 344)

| Category | Count | % of wrong answers | % of all questions |
| --- | --- | --- | --- |
| Arithmetic slip (own formula was right) | 92 | 26.7 | 19.7 |
| Retrieval miss (no gold line in context) | 44 | 12.8 | 9.4 |
| Partial evidence (some gold lines missing) | 47 | 13.7 | 10.1 |
| Wrong source (figure from another report) | 14 | 4.1 | 3.0 |
| Wrong formula (right figures, wrong operation) | 52 | 15.1 | 11.1 |
| Wrong figures picked from complete evidence | 95 | 27.6 | 20.3 |

## oracle  (n = 467, correct = 168 (36.0%), wrong = 299)

| Category | Count | % of wrong answers | % of all questions |
| --- | --- | --- | --- |
| Arithmetic slip (own formula was right) | 90 | 30.1 | 19.3 |
| Retrieval miss (no gold line in context) | 1 | 0.3 | 0.2 |
| Partial evidence (some gold lines missing) | 5 | 1.7 | 1.1 |
| Wrong formula (right figures, wrong operation) | 58 | 19.4 | 12.4 |
| Wrong figures picked from complete evidence | 145 | 48.5 | 31.0 |

## Summary: retrieval vs reasoning (two_stage_structure)

- Retrieval-side errors (miss + partial + wrong source): 211 of 375 wrong answers (56.3%)
- Reasoning-side errors (arithmetic slip + wrong formula + wrong figures): 163 of 375 (43.5%)
- No parsable answer: 1 (0.3%)

## Examples

### No parsable answer

- **Q:** What was the percentage change in Entergy Corporation and Subsidiaries' net revenue from 2010 to 2011, as reflected in the Management's Financial Discussion and Analysis for the year 2011?
  - gold: -2.9% (program: `subtract(4904, 5051), divide(#0, 5051)`) | model: N/A | calculation: `(D4.text_1)`
  - gold lines in context: 0 of 2

### Arithmetic slip (own formula was right)

- **Q:** What is the percentage increase in the base rent for Abiomed's Danvers, Massachusetts facility from the period of November 2008 through June 2010 to the period of July 2010 through February 2014?
  - gold: 60.9% (program: `subtract(64350, 40000), divide(#0, 40000)`) | model: 6% | calculation: `(64350 - 40000) / 40000`
  - gold lines in context: 1 of 1
    - `[D1.text_17] monthly rent under the facility lease is as follows : 2022 the base rent for november 2008 through june 2010 was $ 40000 per month ; 2022 the base `
- **Q:** What was the average write-off of construction-in-progress impairment charges from 2003 to 2005 for American Tower Corporation, as disclosed in the 2014 consolidated financial statements?
  - gold: 5.4 (program: `add(2.3, 4.6), add(#0, 9.2), divide(#1, const_3)`) | model: 4.33333333333 | calculation: `(2.3 + 4.6 + 9.2) / 3`
  - gold lines in context: 1 of 1
    - `[D1.text_5] 2022 construction-in-progress impairment charges 2014for the year ended december 31 , 2005 , 2004 and 2003 , the company wrote-off approximately $ 2`

### Retrieval miss (no gold line in context)

- **Q:** What is the ratio of the AAG Series A Preferred Stock to Single-Dip Equity Obligations as of December 31, 2013, for American Airlines Group?
  - gold: 2.7 (program: `divide(3329, 1246)`) | model: -4.4% | calculation: `(175 - 193.6) / 193.6`
  - gold lines in context: 0 of 2
- **Q:** What percentage of American Airlines Group's total active full-time equivalent employees, as of December 31, 2014, are comprised of U.S. Airways employees?
  - gold: 28.9% (program: `divide(32800, 113300)`) | model: 58% | calculation: `(52,652 / 90,592) * 100`
  - gold lines in context: 0 of 1

### Partial evidence (some gold lines missing)

- **Q:** What percentage of American Airlines Group's total full-time employees in mainline operations as of December 31, 2016, were flight attendants?
  - gold: 24.3% (program: `divide(24700, 101500)`) | model: 92% | calculation: `(24700 / 26900) * 100`
  - gold lines in context: 1 of 2
    - `[D2.table_2] flight attendants | mainline operations: 24700 | wholly-owned regional carriers: 2200 | total: 26900`
- **Q:** What was the net change in millions of asset retirement liability for Apple Inc. from September 29, 2002, to September 27, 2003, as reflected in the company's fiscal 2003 reconciliation of changes in asset retirement liability?
  - gold: 1.7 (program: `subtract(7.2, 5.5)`) | model: 2.2 | calculation: `(7.2 - 5.5) + (1.2 - 0.5)`
  - gold lines in context: 1 of 2
    - `[D1.table_3] asset retirement liability as of september 27 2003 | $ 5.5: $ 7.2`

### Wrong source (figure from another report)

- **Q:** What is the percentage change in the average cost per gallon of aircraft fuel from 2012 to 2013 for American Airlines Group?
  - gold: -3.4% (program: `subtract(3.09, 3.20), divide(#0, 3.20)`) | model: -5% | calculation: `(3.09 - 3.19) / 3.19`
  - gold lines in context: 2 of 2
    - `[D4.table_2] 2012 | gallons consumed ( in millions ): 2723 | average costper gallon: $ 3.20 | total cost ( in millions ): $ 8717 | percent of total operating ex`
    - `[D4.table_3] 2013 | gallons consumed ( in millions ): 2806 | average costper gallon: $ 3.09 | total cost ( in millions ): $ 8959 | percent of total operating ex`
- **Q:** What was the provision for income taxes in 2005, as reflected in the reconciliation table within the notes to consolidated financial statements for Apple Inc.'s 2006 report?
  - gold: $ 129.60 (program: `multiply(480, 27%)`) | model: 480 | calculation: `(D1.table_7.provision for income taxes 2005 as restated ( 1 ))`
  - gold lines in context: 2 of 2
    - `[D1.table_7] provision for income taxes | 2006: $ 829 | 2005 as restated ( 1 ): $ 480 | 2004 as restated ( 1 ): $ 104`
    - `[D1.table_8] effective tax rate | 2006: 29% ( 29 % ) | 2005 as restated ( 1 ): 27% ( 27 % ) | 2004 as restated ( 1 ): 28% ( 28 % )`

### Wrong formula (right figures, wrong operation)

- **Q:** What was the percentage decrease in the minimum required contribution to American Airlines' defined benefit pension plans in 2010 due to the relief act, as reported in the 2014 consolidated financial statements?
  - gold: -14.0% (program: `subtract(460, 525), divide(#0, 525)`) | model: -11% | calculation: `(525 - 460) / 525`
  - gold lines in context: 1 of 1
    - `[D1.text_2] under the relief act , the company 2019s 2010 minimum required contribution to its defined benefit pension plans was reduced from $ 525 million to a`
- **Q:** Did the compensation expense related to Abiomed, Inc.'s employee stock purchase plan, as disclosed in the 2005 Annual Report, increase from fiscal year 2004 to fiscal year 2005?
  - gold: yes (program: `greater(28000, 19000)`) | model: 47% | calculation: `(28000 - 19000) / 19000`
  - gold lines in context: 1 of 1
    - `[D1.text_1] 2005 annual report : financials page 15 notes to consolidated financial statements 2014 march 31 , 2005 in addition to compensation expense related `

### Wrong figures picked from complete evidence

- **Q:** What percentage of American Airlines Group's total bankruptcy settlement obligations as of December 31, 2013, is comprised of labor-related deemed claims?
  - gold: 15.7% (program: `divide(849, 5424)`) | model: 25% | calculation: `849 / 3424 * 100`
  - gold lines in context: 2 of 2
    - `[D1.table_2] labor-related deemed claim | $ 3329: 849`
    - `[D1.table_3] total | $ 3329: $ 5424`
- **Q:** What proportion of American Airlines Group's total bankruptcy settlement obligations as of December 31, 2013, is comprised of single-dip equity obligations, as detailed in the company's consolidated balance sheet for that year?
  - gold: 23.0% (program: `divide(1246, 5424)`) | model: 61% | calculation: `3329 / 5424`
  - gold lines in context: 2 of 2
    - `[D1.table_1] single-dip equity obligations | $ 3329: 1246`
    - `[D1.table_3] total | $ 3329: $ 5424`
