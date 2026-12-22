# Which AI servers need a liquid-cooling RFQ?

[Download the 10-row comparison](cooling.csv) · Public vendor documentation reviewed December 22, 2026

**Start with the exact server model.** Two servers can use the same eight accelerators and require different cooling infrastructure. Among the ten configurations selected for this case, five use air and five use liquid. This sample was chosen to compare designs. Its proportions cannot estimate market share or purchasing demand.

| Vendor | Air | Liquid | Total |
|---|---:|---:|---:|
| Dell | 3 | 3 | 6 |
| Supermicro | 2 | 2 | 4 |
| **Total** | **5** | **5** | **10** |

## Two decisions before requesting a quote

1. **Confirm the chassis and configuration.** Both [Dell MI355X test systems](https://www.dell.com/en-us/infohub/articles/two-paths-to-ai-inference-at-scale-dell-poweredge-xe9785-and-xe9785l-on-mlperf-tm-inference-v6-0) use eight GPUs. The XE9785 uses air, while the XE9785L uses GPU cold plates. Their host processors also differ, so the benchmark cannot isolate the effect of cooling.
2. **Check site infrastructure and scope.** [Supermicro's B200 comparison](https://www.supermicro.com/datasheet/datasheet_SuperCluster_B200_Front_IO.pdf#page=1) offers an 8U air design and a 4U liquid design. For the former, confirm airflow and rack space. For the latter, ask who supplies the coolant distribution unit, what operating limits apply and which parts the vendor allows third parties to supply.

## Data definitions

Each row covers one model and the accelerator configuration named in that row. The evidence field summarizes the linked vendor source. The question field is an original prompt for engineering or procurement.

- **Air** means the vendor describes the selected server as air-cooled.
- **Liquid** means the vendor identifies liquid cooling for the selected server. Auxiliary fans can still cool other components.
- **Hybrid** is reserved for an explicitly mixed accelerator-cooling design. **Optional** applies when the cooling option has yet to be selected. **Unknown** applies when the source does not resolve the design. None of these three labels was needed here.

A liquid designation alone cannot establish two-phase compatibility, permission to change a design or buyer interest.

To reproduce the totals in Excel, insert a PivotTable using the CSV, put `vendor` in Rows and `cooling` in Columns, then count `model` in Values.
