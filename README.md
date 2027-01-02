# Crypto Radar 📡

A beginner-friendly crypto market dashboard, backtesting lab, and **virtual crypto-income research platform** built with Python, Pandas, and Streamlit.

> **Safety notice:** Educational software only. It does not provide financial advice, connect to wallets or exchanges, place trades, stake assets, or lend funds. Scenarios are hypothetical; rewards are not guaranteed and losses are possible.

## Features

- Daily price charts for BTC, ETH, SOL, XRP, and DOGE
- Public historical price data through Yahoo Finance when available
- Clearly labeled deterministic demo data when the live data source is unavailable
- Market data quality panel showing history coverage, latest candle age, missing calendar days, duplicate timestamps, invalid close values, and warnings for stale/demo data
- SMA crossover backtest with adjustable windows, fees, and estimated slippage
- Execution-cost stress test comparing 1×, 2×, and 4× cost assumptions on the same historical dates, with benchmark excess return, drawdown, trade count, and CSV export
- Fair strategy-versus-buy-and-hold comparison after the moving-average warm-up period
- SMA parameter lab comparing fixed settings on chronological training and holdout periods, including holdout return, excess return vs. Buy & Hold, drawdown, and trade count
- Expanding-window walk-forward SMA lab: select settings using only past data, evaluate 2–6 non-overlapping future blocks, chart per-fold strategy/Buy & Hold returns and excess performance, report profitable/outperforming folds, worst/best fold and return variability, visualize SMA selection frequency, compare compounded out-of-sample results, and export CSV
- Drawdown for strategy and benchmark, comparison dates, volatility, Sharpe ratio, CAGR, and trade count
- Signal-driven historical paper trading with virtual cash, simulated trade journal, equity curve, same-period buy-and-hold benchmark, and CSV export
- Strategy-vs-buy-and-hold equity curves
- Return, CAGR, volatility, Sharpe ratio, maximum drawdown, and trade-count metrics
- Downloadable CSV of backtest output
- **Crypto Income Lab:** estimate hypothetical rewards using an assumed APR, duration, and one-off fee
- **Virtual income-method comparison:** compare buy-and-hold, native staking, centralized lending, DeFi lending, and stablecoin yield using user-entered APR, fees, and separate volatile-asset/depeg price scenarios; export CSV and inspect qualitative liquidity and risk notes
- **Price stress test:** compare illustrative -50%, -20%, 0%, and +20% price-change scenarios
- **Research documentation checks:** attach APR/fee assumption sources, verification date, withdrawal terms, and risk notes to saved JSON; flag missing evidence, absent stress tests, and APR assumptions above 30% without treating the result as an investment rating
- **Research journal:** aggregate saved scenario outcomes, show input assumptions and combined-shock results, compare selected entries, flag different principal/duration groups, and export CSV
- **Saved income research scenarios:** keep up to 30 comparison/stress assumptions per browser session; export/import validated versioned JSON backups and recalculate results without trusting stored outputs
- **Passive-income risk stress test:** apply independent APR cuts, additional asset-price declines, and capital-loss haircuts, plus a combined-shock scenario; compare hypothetical ending balances and export CSV
- **Virtual Portfolio:** record simulated buys, sells, reward credits, and fees; mark positions to manually entered prices; review cash, holdings, equity, and profit/loss
- CSV export of the virtual transaction ledger
- Portable JSON backup and restore for the virtual portfolio
- **Opportunity research cards:** manually document specific crypto yield protocols/products, verification source/date, asset/chain, observed rate, withdrawal terms and risks; validate inputs, export CSV and portable JSON backups
- **Protocol Research Scorecard:** score research-documentation completeness (identity, mechanism, asset, chain, source freshness, reward source, withdrawal terms, risk notes, and dated APR evidence), show missing research, and export CSV; explicitly not a protocol safety or investment rating
- **Protocol Comparison Dashboard:** compare saved opportunity cards side by side with separate documentation scores, manual APR history, DeFiLlama APY observations and pool TVL snapshots; filters and CSV export; no combined yield ranking or safety rating
- **Yield research overview:** filter all educational mechanisms by qualitative risk, liquidity/withdrawal type, and saved research documentation completeness; export filtered CSV without implying live APY or a safety ranking
- **Yield Research:** compare buy-and-hold, native staking, centralized lending, DeFi lending, stablecoin yield, and liquidity provision with liquidity notes, qualitative risks, and due-diligence questions; no stale or invented APY claims
- Automated tests for backtesting, paper trading, income scenarios, portfolio accounting, and yield research
- GitHub Actions workflow configured to run tests on pushes and pull requests

## Quick start

Requires Python 3.10 or newer.

### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Streamlit will print a local URL, usually `http://localhost:8501`.

### Run with Docker

```bash
docker build -t crypto-radar .
docker run --rm -p 8501:8501 crypto-radar
```

Then open `http://localhost:8501`. The container runs as a non-root user and includes a basic health check.

## Run tests

```bash
python -m pytest -q
```

## Virtual Portfolio accounting

The virtual portfolio starts with configurable simulated cash. A starting balance becomes locked after the first transaction to keep the ledger internally consistent.

- **BUY:** cash decreases by quantity × transaction price plus fees.
- **SELL:** cash increases by quantity × transaction price minus fees; selling more units than held is rejected.
- **REWARD:** adds units to holdings. The reward is not cash; its value depends on the entered price.
- **FEE:** records a standalone cash expense.
- Portfolio equity = virtual cash + the market value of held assets.
- Profit/loss = current portfolio equity minus starting virtual cash.

Prices are entered manually and are not live quotes. Transactions are stored in Streamlit session state, so the ledger may reset when the app session ends or the app restarts. CSV export is available for keeping a local copy. This is a simplified educational ledger, not tax accounting or a broker statement.

## Crypto Income Lab assumptions

The calculator models a constant user-entered nominal APR compounded monthly. It applies a hypothetical asset-price change to the starting balance plus modeled rewards and subtracts a one-off fee based on the initial balance. It does **not** model taxes, changing rates, lock-up periods, liquidity constraints, stablecoin depegs, slashing, hacks, or provider/protocol failure. A positive yield can still result in an overall loss if the asset price falls.

The income-method comparison uses only user-entered hypothetical APR and fee assumptions. Buy-and-hold is fixed at zero yield; stablecoin products have a separate price-change/depeg input. Results assume monthly compounding and do not risk-adjust returns or model defaults, liquidity freezes, slashing, exploits, or variable rates. The qualitative risk notes are educational and should not be interpreted as provider endorsements.\n\nThe price paths are stress-test examples, not predictions or recommended allocations. Do not interpret the APR field as a live or verified offer.

## Backtest assumptions

The example strategy holds the asset when the fast simple moving average (SMA) is above the slow SMA, otherwise it stays in cash. Signals are shifted by one candle so the strategy does not use the same day's closing price to trade at that close. A configurable fee and estimated slippage are applied when the position changes. Strategy and benchmark use the same comparison window after the slow moving average becomes available; comparison dates and candle count are shown.

The execution-cost stress test repeats the same SMA signals and history with 1×, 2×, and 4× the selected fee and slippage assumptions. It helps show whether a strategy's historical result is fragile to trading costs. Multipliers are illustrative, not exchange-specific estimates; this does not model order-book depth, actual spread, taxes, or market impact.

The walk-forward lab starts with at least 90 training candles (or half the selected history, whichever is greater). Users can choose 2–6 non-overlapping test blocks. For each later test block, it selects the candidate SMA pair with the best net return on the preceding expanding training history, then reports out-of-sample return, Buy & Hold, drawdown, and position changes. It requires at least 120 valid candles. Combined out-of-sample returns compound the three held-out blocks; training periods are not counted. The stability panel counts profitable and benchmark-beating folds, shows best/worst test returns and variation across fold returns, and counts how often each SMA pair was chosen. Two to six folds remain a small sample; these diagnostics do not establish statistical significance or predict future performance. The cross-asset comparison runs the same historical method and assumptions on selected symbols, identifies demo-data rows, and warns if test dates differ. It is not a multi-asset portfolio simulation. Candidate selection, modeled fees, and one-bar signal lag are fixed by the code. Repeatedly inspecting results and editing candidate sets can still introduce selection bias.

The SMA parameter lab uses a chronological 70% training / 30% holdout split and reports the later period separately. It is intended to reduce accidental tuning on the full history, but repeated inspection of holdout results can still introduce selection bias; a proper walk-forward test and more realistic execution modeling would be needed before drawing strong conclusions.

This is an educational daily-close model, not a production trading engine. It uses a flat slippage estimate rather than a live bid/ask spread; taxes, exchange outages, funding, liquidity constraints, and actual order execution are not modeled. Parameter tuning can overfit historical data.

## Paper Trading

The Paper Trading tab replays the selected SMA signal over historical candles using virtual cash and records simulated buys/sells, equity, drawdown, fees, and estimated slippage. It is a historical simulation, not a forward-running live paper account, and it never submits exchange orders.

## Portfolio backups

Download the virtual portfolio as JSON before ending a session, then upload that file later to restore the ledger. CSV exports are also available. The hosted app deliberately does not store every visitor's portfolio in a shared server database.

## Publish on Streamlit Community Cloud

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with GitHub.
2. Choose **Create app**, select repository `olgamiran/crypto-radar`, branch `main`, and main file `app.py`.
3. Deploy and wait for the build to finish; Streamlit will provide the app URL.
4. Check the Market & backtest and Paper Trading tabs after deployment.

Deployment must be initiated by the repository owner from their account; it has not been published by this commit. Hosted filesystem storage may be ephemeral, so use portfolio backups. Do not commit API keys or secrets.

## Project structure

```text
crypto-radar/
├── app.py
├── crypto_radar/
│   ├── __init__.py
│   ├── data.py
│   ├── backtest.py
│   ├── income.py
│   ├── portfolio.py
│   └── yield_research.py
├── tests/
│   ├── test_backtest.py
│   ├── test_income.py
│   ├── test_portfolio.py
│   └── test_yield_research.py
├── .github/workflows/tests.yml
├── Dockerfile
├── .dockerignore
├── requirements.txt
├── pytest.ini
├── .gitignore
├── CHANGELOG.md
└── LICENSE
```

## Roadmap

- [x] Add a virtual crypto-income scenario calculator
- [x] Add illustrative price stress scenarios
- [x] Add a virtual portfolio ledger with accounting validation
- [x] Add an educational yield-mechanism catalogue with risk notes
- [x] Add explicit scenario comparison templates for staking, lending, stablecoins, and holding
- [ ] Add historical yield inputs with a source and timestamp for every rate
- [x] Add protocol research documentation scorecard with evidence gaps and source freshness checks
- [x] Add chronological train/test SMA comparison
- [x] Add execution-cost stress testing
- [x] Add expanding-window walk-forward evaluation
- [x] Add portable JSON backup and restore for virtual portfolio history
- [ ] Add private durable storage for deployed multi-user use (requires authentication and per-user storage)
- [x] Add Docker packaging for reproducible local runs
- [ ] Publish a demo with Streamlit Community Cloud

## Risks and learning resources

Crypto staking, lending, and yield products can involve market, custody, technical, liquidity, counterparty, and regulatory risks. High advertised rates are not guarantees. Read the Austrian Financial Market Authority's overview before researching real products: [FMA Austria — Which crypto-assets and services are regulated?](https://www.fma.gv.at/en/investments/which-crypto-assets-and-services-are-regulated-and-which-are-not/).

## License

This project is released under the MIT License. See [LICENSE](LICENSE).

## Deploy to Streamlit Community Cloud

1. Push the project to a public GitHub repository.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create a new app and select this repository, the `main` branch, and `app.py` as the entry point.
3. Deploy the app. Later commits pushed to the selected branch normally trigger a redeploy; check the app's **Manage app** logs if startup fails.
4. Open the public app URL and verify each tab after deployment.

The repository includes `.streamlit/config.toml` with basic server defaults. Do not put API keys, passwords, wallet seed phrases, or other secrets into source files or commit them to GitHub.

## Important persistence note

Streamlit session state is temporary. The virtual portfolio is not a cloud database: a session can reset after a browser reconnect, app restart, or redeploy. Export the CSV ledger and download a JSON backup regularly if you want to keep your virtual records. A downloaded backup stays on your own device unless you choose to share it.

Paper Trading replays historical daily candles; it is not a persistent live simulation and does not submit orders. Results depend on the selected date range, SMA windows, fees, and estimated slippage. Treat all outputs as educational experiments rather than forecasts or financial advice.

## Passive-income risk stress test

In Crypto Income Lab, enter a virtual balance, duration, assumed APR, fee, and baseline asset-price change. The risk stress test shows five outcomes: baseline, APR reduction, additional price decline, capital-loss haircut, and combined shocks. APR cuts are relative reductions of the assumed annual rate for the entire modeled period. Price shocks are additional percentage-point declines capped at -100%; capital-loss haircuts reduce the recoverable final balance after other modeled effects. These are user-defined illustrations, **not** estimates of likelihood, statistical worst cases, or financial recommendations. The calculator cannot model insolvency resolution, withdrawal freezes, smart-contract exploits, tax treatment, or changing rates through time.

## Save and restore income research

After running a method comparison or passive-income stress test, open **Saved virtual research scenarios** in Crypto Income Lab. Give the latest calculation a name and save it for the current Streamlit session. Download its JSON backup for long-term local storage; upload that file and select **Import saved scenario** to restore it in another session. Select **Recalculate saved scenario** to regenerate results from the original assumptions. This is not a server-side account or durable database: session entries may disappear when the session ends, so download backups you want to keep. JSON imports are validated and capped at 100 KB; the app stores no wallet credentials or real transactions.

## Research journal

The **Research journal** appears after saving at least one income-method comparison or risk stress scenario. It recomputes the saved assumptions, shows baseline outcomes for each method and combined-shock outcomes for stress tests, and lets you select saved entries to inspect assumptions side by side. Export the journal as CSV. Starting balance and duration are explicit; dollar outcomes with different starting balances or durations are **not directly comparable**. The journal is a temporary, session-scoped research aid, not a history of real investments or measured performance.

## Research documentation quality

In **Saved virtual research scenarios**, select a scenario and record the source or explanation for rate/fee assumptions, the date checked, withdrawal conditions, and key risks. Notes are saved with the scenario and included in its downloadable JSON backup. The research journal displays completeness and warnings, including missing notes, comparison-only snapshots without combined-shock stress testing, and APR assumptions over 30% that warrant extra scrutiny. A fully documented scenario is **not necessarily safe, accurate, or attractive**; the checks assess documentation only. Date strings are checked for validity and future dates are flagged.

## Yield research overview

The **Yield Research** tab now includes a filterable overview of six educational mechanisms. Filter by category, broad qualitative risk, withdrawal/liquidity considerations, and research-documentation coverage. Saved Crypto Income Lab scenarios are matched to catalogue mechanisms when their method names correspond, and the strongest documentation coverage is displayed. Coverage reflects only the current Streamlit session; it does not establish that sources are accurate or a product is safe. The overview is not a live APY feed, investment recommendation, or quantitative risk ranking. Export filtered results as CSV.

## Opportunity research cards

Under **Yield Research → Research opportunity cards**, create a manually entered note for a specific protocol or product. Record its name, provider, mechanism, asset, network, primary source URL, date checked, optional observed APR, reward mechanism, withdrawal terms and risks. The app validates inputs, displays documentation gaps, supports CSV export and per-card JSON export/import. Up to 50 cards can be kept in the current browser session; download JSON for durable backup. These are **user-supplied, unverified research notes**, not a feed of current opportunities, a provider endorsement, a recommendation, or a guarantee. Never enter wallet keys, passwords or other secrets.

## Virtual simulations from opportunity cards

If a research card includes a manually observed APR, the **Research opportunity cards** section lets you set a virtual starting balance, duration, one-off fee, and assumed asset-price change. The app builds a baseline calculation and a separate stress test with adjustable relative APR reduction, additional price shock, and capital-loss haircut. The card's source URL, checked date, withdrawal terms, and risk notes are carried into both versioned income-research snapshots. You can export the assumptions as JSON or add both snapshots to the current session's saved income research for replay in the Research journal. The APR is never fetched or verified by the app; it is treated only as a user-entered assumption. Simulations do not model probabilities, taxes, all protocol mechanics, or guarantee outcomes. No funds or wallets are used.


## Opportunity experiment history and fair comparisons

After running a virtual simulation from an opportunity card, choose **Save this run to experiment history**. The session history records the manually supplied APR, virtual principal, duration, fee, assumed asset-price change, baseline ending value, combined-shock ending value, source URL, verification date, withdrawal terms, and risk notes. The comparison table includes only groups with the same virtual principal and duration; runs with different starting balances or terms are not ranked together. Export the full history as JSON for a local backup and comparable results as CSV. History is session-scoped and can reset when the browser session ends or the app restarts. These are hypothetical calculations from user-entered assumptions, not measured provider performance, forecasts, or investment recommendations.


## Import and merge experiment history

In **Yield Research → Experiment history and protocol comparison**, upload a previously exported experiment-history JSON backup and choose **Import and merge experiment history**. The app validates the version, record structure, timestamps, numeric assumptions, source URLs, and limits before changing the current session. Imported records are merged with current history; exact duplicate entries are skipped. The combined session limit is 200 experiments and uploads are limited to 500 KB. Export a backup before clearing or replacing a session. Import does not create permanent cloud storage: the merged history remains in Streamlit session state until the session ends or the app restarts.


## Historical APR observations

Under **Yield Research → Historical APR observations**, manually record an observed APR with its date, source URL, protocol, mechanism, and asset. Filter the history and view a line chart for a selected opportunity after at least two observations on different dates. Compare multiple opportunities on one chart when they share the same asset and yield mechanism. Configurable APR change alerts flag large moves between the latest two distinct dates using absolute percentage-point and/or relative thresholds; export alerts as CSV. These alerts are descriptive only, based on manually entered snapshots, and do not verify a market event;  duplicate same-day entries use the latest recorded value and missing dates are not treated as zero. Export JSON for backup and CSV for analysis; validated JSON imports merge with the current session and skip exact duplicates. The history is session-scoped, limited to 500 observations, and is not a live APY feed. A recorded rate is a user-supplied snapshot, not independently verified, guaranteed, or predictive. Use comparable source definitions (APR vs. APY, incentives included/excluded, same pool and asset) when interpreting changes.


## Automatic historical APY (DeFiLlama)

The optional **Automatic historical APY — DeFiLlama** panel fetches daily APY history for an earn-pool UUID through DeFiLlama's v2 API. It records the pool ID, observation date, 1-day average APY, optional TVL, and source endpoint. APY is deliberately stored separately from manually entered APR: the two metrics must not be mixed in one chart or alert rule.

**Important access requirement:** DeFiLlama has deprecated its old free yield endpoints; the current v2 earn-history endpoint requires an API plan and API key. To enable it in Streamlit Community Cloud, add a secret named `DEFILLAMA_API_KEY` in the app's settings. For local use, add the same key to `.streamlit/secrets.toml` (never commit that file). The key is sent only in the HTTPS request header and is not included in exported history. Without a configured key, manual APR research remains available and the automatic panel stays disabled.

The panel requires a DeFiLlama pool UUID, selected manually by the user, and supports 30-day, 90-day, or maximum available history. Fetched records are session-scoped; export JSON for backup or CSV for analysis. Provider-reported APY and TVL are not independently audited and may change with methodology or source coverage. This feature does not connect to wallets, stake assets, lend funds, or execute transactions.

## APY Research Intelligence

The **APY Research Intelligence** panel analyzes saved historical APY observations by pool/opportunity. It reports observation coverage, latest/mean/median APY, population variability, latest daily change, observed 7-day and 30-day changes, and peak-to-trough decline across the available series. Configurable minimum history prevents short samples from being presented as meaningful stability evidence. Descriptive flags highlight unusually variable histories, material observed declines, and large latest-day changes; the report can be exported as CSV. Same-day observations are deduplicated using the last supplied value. The diagnostics are simple historical heuristics, not statistical significance tests, safety ratings, forecasts, or proof of a protocol problem. They depend on the selected history window and provider data quality. APY remains distinct from manually entered APR.


## DeFiLlama pool catalogue

The **DeFiLlama pool catalogue** uses the paginated `/yields/v2/earn/query` API to browse earn pools by protocol slug, network slug, and minimum TVL. The returned page can be filtered by asset symbol in the app. Each row shows pool ID, protocol, network, token symbol, TVL, and provider-reported current, 7-day, and 30-day APY where available. Pagination is explicit; change the page number to browse further results. Choose a pool from the catalogue to prefill its UUID in the historical APY loader. This feature requires the same DeFiLlama API plan/key described above. Results are snapshots, not endorsements or verified offers; verify pool identity and risk details at the provider before using the data.

## DeFiLlama pool monitor

In **Yield Research → DeFiLlama pool catalogue**, save a pool snapshot explicitly after selecting a result. Search the catalogue again later and save another snapshot to compare the provider-reported current APY and TVL. The monitor flags a decrease only when the change between the latest two saved snapshots crosses the user-selected thresholds. Missing metrics and zero baselines are skipped to avoid misleading percentage calculations.

Snapshots are stored in the current Streamlit session. The monitor can chart saved APY and TVL trends separately for each pool once at least two observations exist. Export the versioned JSON backup to keep observations and import it later; exact pool/timestamp duplicates are skipped. The monitor does not poll in the background, send notifications, or guarantee that catalogue data is current between requests. A decline is a prompt for further research, not proof of protocol distress or an investment signal. This feature uses the existing DeFiLlama API key configuration and does not connect to wallets or place transactions.

## Pool change event log

The DeFiLlama pool monitor can record detected APY and TVL decreases in a separate event log. Detection still compares only the two latest snapshots explicitly saved by the user; nothing runs in the background. After reviewing the current alerts, choose **Record detected changes in event log** to retain them. Duplicate events for the same pool, alert type, and observation timestamp are skipped. The event log supports CSV export and versioned JSON backup/import with merge and deduplication, up to 1,000 events per session. Event history is session-scoped and should be exported for durable local storage. Events describe changes in provider snapshots; they do not prove a cause, protocol incident, or loss of funds. Withdrawal-term or contract changes are not monitored automatically.



## Research Review Notes

The **Research Review Notes** journal records manual follow-up checks for saved opportunity cards. Each note captures the review date, subject and source URL, change category (APR/APY, reward source, withdrawal terms, risk disclosure, source availability, contract/product changes, no material change, or other), a summary, previous and new state, and a follow-up action. Notes are separate from the current card and are not overwritten. The journal supports CSV export and versioned JSON backup/restore with duplicate detection; it is session-scoped unless exported. This is a manual research log, not an automated change monitor or independent verification of provider statements.
\n## Protocol Research Timeline

The **Protocol Research Timeline** brings dated research records into one chronological view: source-check dates from opportunity cards, manually recorded APR observations, provider-reported historical APY observations, and APY/TVL decrease events explicitly recorded in the DeFiLlama pool-event log. A filter can show one event type, and the visible timeline can be exported as CSV. APR, APY, and TVL changes remain separate metrics and are never combined into a yield score. Records without a valid date are omitted. The timeline is an index of saved session data, not a live feed or proof of a protocol incident. It is session-scoped; use the underlying JSON backups for durable storage.

## Research Change Detector

The **Research Change Detector** reviews saved research records for changes that cross configurable thresholds. APR is compared only with APR for the same opportunity, protocol, asset, and mechanism; provider-reported APY is compared separately by pool ID. Same-day observations are reduced to the latest recorded value. Saved pool snapshots can trigger a TVL-decrease row for the same pool. Manual Research Review Notes about reward sources, withdrawal terms, risk disclosures, source availability, and contract/product changes appear as a separate **Manual review note** origin; they are not treated as machine-detected or independently verified events. The table supports metric filtering and CSV export. The detector runs only when the app renders from the current session's saved data; it does not poll sources, send notifications, infer causes, or rate protocol safety. APR, APY, and TVL remain separate metrics.


## Research Priority Queue

The **Research Priority Queue** combines saved source-freshness statuses, threshold-crossing changes from the Research Change Detector, manual review notes, and documentation gaps into an explainable follow-up work queue. Each opportunity receives a capped workflow score with visible reasons and a suggested next research action. Stale sources, due or missing checks, recorded changes, incomplete terms/risk notes, and sparse documentation coverage increase priority. The queue is built from the current session's saved cards and observations; it does not fetch or verify sources, predict losses, assess protocol safety, or recommend investments. Its points are workflow weights, not probabilities or a yield ranking. Export the filtered queue as CSV.


## Research data integrity audit

Under **Yield Research → Research Data Integrity Check**, run a read-only audit across the supported research collections. It checks opportunity-card, APR-observation and review-note schemas; detects invalid date fields in supported records; reports exact duplicate objects; and flags conflicting APR values for the same protocol, asset, mechanism and observation date. Findings can be exported as CSV. The audit never edits or deletes records. Conflicts require manual review against the original source and do not imply a protocol is unsafe.

## Complete research backup and restore

Under **Yield Research → Research Data Backup & Restore**, download one versioned JSON file containing opportunity cards, manual APR observations, provider APY observations, pool-monitor snapshots and events, review notes, experiment history, and saved virtual income scenarios. Upload the same file in a later session to restore these collections together. Restore validates the complete bundle and all collection limits before replacing current session records; it does not merge them. Download a backup of current records first if they must be preserved.

The backup is stored on the user's device after download. It does not create durable server-side storage: Streamlit Community Cloud's local filesystem and session state may be reset on restart or redeploy. No cloud database, account linking, or paid service is required.

## Research Portfolio

The **Research Portfolio** consolidates each saved opportunity card with its manual source-freshness status, documentation-completeness score, research priority, detected/manual change count, and latest manual review date. It includes summary counts, a priority filter, and CSV export. The portfolio is assembled from records in the current Streamlit session and does not create a durable database or fetch/verify sources. Its priority and documentation fields are research workflow aids, not protocol safety, legitimacy, solvency, or investment ratings. Export the underlying JSON backups and CSV reports when durable records are needed.


## Research Change History

Under **Yield Research → Research Change History**, upload two complete versioned research backups (older and newer) to compare every supported collection. The report counts added, removed, and unchanged records and exports individual differences as CSV. Matching uses canonical exact record content and preserves duplicate counts; a changed record is represented as one removal plus one addition because the tool does not guess record identity. The comparison is read-only and does not restore, merge, or modify either backup. Each uploaded file is limited to 2 MB. Keep both original backups if you need to restore a prior state.


## Research backup integrity verification

New complete research backups include a SHA-256 checksum calculated from the canonical JSON representation of all supported research collections. The app displays the checksum when exporting and verifies it before restoring or comparing a backup. If collection data is changed or corrupted after export, validation rejects the file before session data is replaced. Older version-1 backups without a checksum remain supported for compatibility, but they cannot receive this integrity verification. A checksum detects accidental changes; it does not prove who created a file or protect against deliberate edits where an attacker also recalculates the checksum.


## Research Data Quality Dashboard

Under **Yield Research → Research Data Quality Dashboard**, build a read-only overview of saved opportunity-card documentation and source freshness. Documentation coverage is calculated from four explicit fields: network/chain, reward source, withdrawal/lock-up terms, and risk notes. The dashboard lists missing fields per opportunity and counts the most common gaps. Observed APR is optional and is deliberately excluded from the completeness denominator.

The dashboard also reports the existing integrity-audit totals and source freshness based on the manually recorded check date. Fresh/review-due/stale thresholds can be adjusted. CSV exports are available for opportunity documentation and source-freshness details. The report is built on demand and reflects the current Streamlit session; it does not crawl source URLs, verify provider claims, or modify records. Documentation coverage and freshness are workflow indicators only, not protocol safety, legitimacy, solvency, or investment ratings.
