---
title: Remembering Values
order: 5
---

A test often needs a value it only learns while running: the name of the order it just saved, a rate on a report, or a record that exists in the site. Remember it in a variable, then use it as `{{name}}`.

| Action | Selector | Value | Remembers |
|---|---|---|---|
| `store_url` | | variable name | the current page's URL |
| `store_text` | element | variable name | an element's text or an input's value |
| `store_value` | report column or form field | variable name | a value from Frappe's data (same names as [expect_value](../building-tests/checks.md)) |
| `store_record` | `Doctype.field[filters]` | variable name | a field of a record in the site |

## Example: compare two pages

```
store_value     Valuation Rate[Item Code=WIDGET-01]     grn_rate
goto            /app/query-report/Stock Ledger
expect_value    Valuation Rate[Item Code=WIDGET-01]     {{grn_rate}}
```

## store_record: pick data before using it

`store_record` reads the site's data through the run's own session, so the run's user must be allowed to see it. The **oldest** match wins.

```
Doctype.field[filter, filter, ...]
```

| Filter | Meaning |
|---|---|
| `warehouse=Stores` | equals |
| `actual_qty>0` (also `<`, `>=`, `<=`, `!=`) | compares |
| `item_code like WID%` | matches a pattern (`%` is any text) |
| `status in Open\|Replied` | one of several values |

Example: an item that is in stock and not reserved:

```
store_record   Bin.item_code[warehouse=Stores, actual_qty>0, reserved_qty=0]   item
set_field      items[1].item_code                                              {{item}}
```

## Secret values

If the variable name starts with `secret_`, the remembered value is masked in the report from then on.
