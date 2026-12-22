# Local performance observations

A synthetic threshold planner test created zero-stock catalogues with one qualified supplier, no open orders and a scheduled forecast preference. Timings include generating proposals and collecting item IDs. Three consecutive runs per size, milliseconds, on one development machine.

| Items | Run 1 | Run 2 | Run 3 |
|---:|---:|---:|---:|
| 10 | 0.04 | 0.02 | 0.02 |
| 100 | 0.15 | 0.15 | 0.15 |
| 1,000 | 1.72 | 2.58 | 1.54 |
| 10,000 | 16.62 | 16.87 | 16.89 |

Reproduce via test_stock_scale in backend/tests/test_review_regressions.py with pytest output capture disabled. These measurements exclude database loading, network transfer, browser rendering, forecasting and confirmation. Open lines and suppliers are indexed for this planning pass. Dense order history, multiple suppliers and competing writers still need load tests.

An eight-role Chrome run took 234–364 ms from local page navigation through automated login and clicking the first daily link. That first link is Overview. This does not measure human productivity. Financial books overflow at 1280 CSS pixels fell from 149 pixels to zero for admin in both languages.

The control centre filters receipts to active jobs and today's finishes. It still scans relevant company collections for notices. The stock picker transfers all candidates. Active jobs remain uncapped so a stop control is reachable. Before scale testing, capture SQL plans, measure memory and payload size and use representative tenant sizes. No concurrency, percentile latency, service capacity, uptime or recovery objective has been demonstrated.
