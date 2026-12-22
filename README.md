# Semiconductor operations analytics

**Why did inventory days rise when average inventory fell?** In Microchip's fiscal year ending March 2025, average inventory fell 1.2% while daily cost of sales fell 26.5%. A 63.1-day increase in inventory days followed. The first question for an operations review is what changed in volume, cost and product mix.

This portfolio pairs that inventory analysis with a manufacturing data audit and a server RFQ comparison. All three are independent analyses of public information. No customer records or internal transactions are included.

**[Open live dashboard](https://xujiahengbill-bot.github.io/semiconductor-operations-analytics/)** · [SQL views](sql/operations.sql) · [Python pipeline](src/build.py) · [Tests](tests/test_operations.py)

Choose a fiscal year and a company, compare test cleaning rules, or filter server configurations. For offline use, download [dashboard.html](reports/dashboard.html) and open it in a browser.

[![Inventory comparison and decomposition for Microchip](reports/preview.png)](https://xujiahengbill-bot.github.io/semiconductor-operations-analytics/)

## 1 · Inventory and cost of sales

I extracted 80 original Form 10-K filings for 12 semiconductor and equipment issuers from [SEC EDGAR Companyfacts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). Each [input row](data/annual.csv) records the filing date, accession number, tags and original filing link. These are company-wide figures. Fiscal end years 2020–2025 cover all twelve companies. The 2026 group has eight filings available by December 22, 2026.

| Microchip | FY ended March 2024 | FY ended March 2025 |
|---|---:|---:|
| Average inventory, USD millions | 1,320.45 | 1,304.75 |
| Cost of sales, USD millions | 2,638.7 | 1,933.7 |
| Fiscal days | 366 | 365 |
| Days inventory outstanding | 183.2 | 246.3 |

The [2025 filing](https://www.sec.gov/Archives/edgar/data/827054/000082705425000077/mchp-20250331.htm) reports the year-end inventory and expense figures. I calculated days inventory outstanding (DIO) using the mean of opening and closing inventory divided by the cost of sales per fiscal day. My two-point average can differ from company metrics based on quarterly or monthly balances.

- The [extractor](src/extract_sec.py) accepts consolidated USD facts and filters duration facts to 350–380 days. It selects the current period within each original 10-K, keeps matching opening and closing balances, and rejects conflicting alternative tags. It checks gross profit against revenue less cost of sales where available, covering 66 of 80 filings.
- SQL uses `LAG` within each ticker. It changes average inventory first at the prior daily cost, then updates the cost denominator at current inventory. For Microchip the two effects are **−2.2 and +65.3 days**. Reversing the order reallocates the interaction. Both orders reconcile to the same total.
- The [output](reports/inventory.csv) includes 68 annual changes. Use the same issuer over time, then review volume, aging, unit costs and mix before changing stocking policy. Fiscal cutoffs, acquisitions and business models complicate cross-company comparisons. The calculations alone cannot establish obsolescence or demand.

## 2 · Line-test data quality

**Should a missing measurement remove a test from the reported failure rate?** Every one of the 1,567 historical tests has at least four missing measurements. Removing all incomplete rows would leave zero observations and an undefined rate.

The [distributed SECOM files](https://archive.ics.uci.edu/dataset/179/secom) contain 590 measurement columns per row plus a separate label and timestamp. The catalog reports 591 features. The parser counts only numeric measurement positions. The timestamp repeats across records, so I paired files by their original line order and retained a stable row ID.

| Maximum missing share per signal | Signals kept | Tests complete on those signals | Failures retained | Filtered rate |
|---|---:|---:|---:|---:|
| 0% | 52 | 1,567 | 104 | 6.64% |
| 1% | 487 | 1,477 | 100 | 6.77% |
| 5% | 538 | 1,393 | 99 | 7.11% |
| 100% | 590 | 0 | 0 | Undefined |

Across [nine scenarios](reports/retention.csv), the first filter is on columns. Only after selecting the signals do I require a row to be complete. The headline metric uses all 104 failures and all 1,567 labels. For follow-up, review the four failures lost under the 1% rule with a process expert before using that subset. The threshold is illustrative. July and October are partial months in the [monthly results](reports/monthly.csv). No causal conclusion or yield improvement is claimed.

Michael McCann and Adrian Johnston (2008), [SECOM](https://doi.org/10.24432/C54305), UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The included [original ZIP](data/secom.zip) is unchanged. All summaries, missingness counts and scenario comparisons here are derived transformations. Labels are −1 for pass and +1 for fail.

## 3 · AI server quote scoping

**Can a GPU name determine the cooling quote?** The [configuration matrix](data/cooling.csv) covers ten selected server designs from six Dell and Supermicro sources. The [SQL comparison](reports/quote_review.csv) identifies three accelerator families present in both air and liquid designs. Dell's [XE9785 and XE9785L](https://www.dell.com/en-us/infohub/articles/two-paths-to-ai-inference-at-scale-dell-poweredge-xe9785-and-xe9785l-on-mlperf-tm-inference-v6-0) illustrate why the exact chassis matters even with eight MI355X GPUs in both systems.

The [RFQ decision memo](data/cooling.md) specifies the decision rules. Each record links to a vendor document and adds an original question for engineering or procurement. The selected configurations provide no estimate of market share, purchase intent, two-phase compatibility or actual RFQ volume.

## Reproduce

Python 3.10+ with SQLite 3.25+ is sufficient. The standard build uses only bundled public inputs. No network access or external packages are needed.

```bash
python3 src/build.py
python3 -m unittest discover -s tests -v
```

The build regenerates five CSVs and the offline dashboard in `reports/`. It writes the same dashboard to `docs/index.html` for GitHub Pages. The preview image is an illustrative screenshot. GitHub Actions runs the tests and checks that both copies reproduce exactly.

The optional `python3 src/extract_sec.py` step regenerates the compact financial input from a local cache or [SEC Companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0000827054.json). For network access set `SEC_USER_AGENT` to an organization and maintained contact email and follow [SEC fair access guidance](https://www.sec.gov/about/developer-resources). The extraction date cutoff is fixed, and the script will stop if panel coverage changes. Keep the bundled snapshot to reproduce the published numbers.

**Scope and tools** · AI-assisted coding and documentation. The repository includes the queries, data lineage, deterministic checks and specific limitations behind the findings. No employer endorsement is implied.
