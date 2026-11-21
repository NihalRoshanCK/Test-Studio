---
title: Data Driven Tests
order: 8
---

Run the same steps for many inputs. Paste a CSV table into the test's **Data Rows (CSV)**:

```csv
customer,item,qty
ACME Ltd,WIDGET-01,5
Globex,WIDGET-02,12
Initech,WIDGET-03,1
```

Each column becomes a variable (`{{customer}}`, `{{item}}`, `{{qty}}`), and the test's steps run once per row.

![A data-driven run](../images/run-rows.png)
*One run, three rows: each row's steps are grouped under the row's values.*

- Each row reports on its own in the run.
- A failing row skips only its own remaining steps; the other rows still run.
