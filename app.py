from __future__ import annotations

import pandas as pd
import streamlit as st

from crypto_radar.backtest import compare_execution_cost_scenarios, compare_sma_parameter_sets, run_backtest, summarize_walk_forward_stability, walk_forward_sma_evaluation
from crypto_radar.data import SYMBOLS, assess_price_data, fetch_prices
from crypto_radar.income import build_scenarios, calculate_income_scenario, compare_income_methods, stress_test_income_methods, validate_income_snapshot, evaluate_income_snapshot, build_income_research_journal, assess_income_research_quality
from crypto_radar.opportunities import validate_opportunity_card, opportunity_card_quality, build_opportunity_table, build_virtual_income_snapshots
from crypto_radar.experiment_history import build_experiment_record, compare_experiment_records, import_experiment_history
from crypto_radar.portfolio import build_portfolio_snapshot
from crypto_radar.paper_trading import simulate_sma_paper_trades
import json
from crypto_radar.apr_history import build_apr_observation, add_apr_observation, filter_apr_observations, import_apr_observations, build_apr_comparison_rows, detect_apr_changes
from crypto_radar.defillama import fetch_apy_history, fetch_earn_pools
from crypto_radar.pool_monitor import add_pool_snapshot, detect_pool_alerts, export_pool_monitor, import_pool_monitor
from crypto_radar.pool_events import add_pool_events, export_pool_events, import_pool_events
from crypto_radar.apy_intelligence import analyze_apy_observations, flatten_apy_flags
from crypto_radar.research_scorecard import build_protocol_research_scorecard
from crypto_radar.protocol_comparison import build_protocol_comparison
from crypto_radar.research_timeline import build_research_timeline
from crypto_radar.research_change_detector import detect_research_changes
from crypto_radar.research_priority import build_research_priority_queue
from crypto_radar.research_portfolio import build_research_portfolio, summarize_research_portfolio
from crypto_radar.source_tracker import build_source_review_queue, summarize_source_status  # manual date-based source freshness
from crypto_radar.research_reviews import CHANGE_TYPES, build_review_note, add_review_note, export_review_notes, import_review_notes
from crypto_radar.yield_research import get_categories, get_research_methods, build_yield_research_overview, filter_yield_research_overview
from crypto_radar.research_backup import MAX_BACKUP_BYTES, export_research_backup, restore_research_backup
from crypto_radar.research_audit import audit_research_data
from crypto_radar.research_diff import compare_research_backups
from crypto_radar.research_quality import build_research_quality_report

st.set_page_config(page_title="Crypto Radar", page_icon="📡", layout="wide")
st.title("📡 Crypto Radar")
st.caption("Market research, strategy backtesting, and hypothetical crypto-income scenarios. Educational use only; not investment advice.")


@st.cache_data(ttl=900, show_spinner=False)
def load_market_prices(symbol: str, period: str):
    """Cache market data briefly so UI interactions do not repeatedly call the provider."""
    return fetch_prices(symbol, period)

with st.sidebar:
    st.header("Market settings")
    label = st.selectbox("Asset", list(SYMBOLS.keys()))
    symbol = SYMBOLS[label]
    period = st.selectbox("History", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=3)
    st.divider()
    st.header("Backtest settings")
    period_days = {"1mo": 30, "3mo": 90, "6mo": 180, "1y": 365, "2y": 730, "5y": 1825}[period]
    slow_max = min(250, period_days)
    fast_window = st.slider("Fast SMA (days)", min_value=2, max_value=min(100, slow_max - 1), value=min(20, slow_max - 1))
    slow_window = st.slider("Slow SMA (days)", min_value=3, max_value=slow_max, value=min(50, slow_max))
    fee_pct = st.number_input("Fee per position change (%)", min_value=0.0, max_value=5.0, value=0.1, step=0.05)
    slippage_pct = st.number_input("Estimated slippage per change (%)", min_value=0.0, max_value=5.0, value=0.05, step=0.05)

market_tab, paper_tab, income_tab, portfolio_tab, yield_tab = st.tabs(["📊 Market & backtest", "🧾 Paper Trading", "🧪 Crypto Income Lab", "💼 Virtual Portfolio", "🔎 Yield Research"])

with market_tab:
    prices, source_label = load_market_prices(symbol, period)
    st.info(f"Data source: {source_label}. Verify data independently before making decisions.")
    data_quality = assess_price_data(prices)
    with st.expander("🩺 Market data quality", expanded="DEMO DATA" in source_label or (data_quality["latest_age_days"] is not None and data_quality["latest_age_days"] > 3)):
        q1, q2, q3, q4 = st.columns(4)
        q1.metric("Daily bars", f"{data_quality['bars']:,}")
        q2.metric("History starts", str(data_quality["start_date"] or "N/A"))
        q3.metric("Latest candle", str(data_quality["end_date"] or "N/A"))
        q4.metric("Latest age", f"{data_quality['latest_age_days']} day(s)" if data_quality["latest_age_days"] is not None else "N/A")
        st.caption(
            f"Missing calendar days across the series: {data_quality['missing_calendar_days']}. "
            f"Largest gap: {data_quality['max_gap_days']} day(s). "
            f"Duplicate timestamps: {data_quality['duplicate_timestamps']}. "
            f"Invalid close rows: {data_quality['invalid_close_rows']}."
        )
        if "DEMO DATA" in source_label:
            st.warning("These are generated demonstration prices, not actual market history. Do not use them to evaluate a real trading strategy.")
        if data_quality["latest_age_days"] is not None and data_quality["latest_age_days"] > 3 and "DEMO DATA" not in source_label:
            st.warning("The latest available candle is more than three days old. Results may not reflect current market conditions.")
        if data_quality["missing_calendar_days"] > 3:
            st.warning("The price history contains multiple missing calendar days; backtest results may be affected.")
    if fast_window >= slow_window:
        st.warning("Fast SMA must be smaller than Slow SMA. Adjust the sliders to run the backtest.")
    else:
        result, metrics = run_backtest(prices, fast_window, slow_window, fee_pct, slippage_pct)
        latest = float(prices["Close"].iloc[-1])
        previous = float(prices["Close"].iloc[-2]) if len(prices) > 1 else latest
        change = (latest / previous - 1) * 100 if previous else 0
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Latest close", f"${latest:,.2f}", f"{change:+.2f}% daily")
        c2.metric("Strategy return", f"{metrics['strategy_return']:.2%}")
        c3.metric("Buy & hold return", f"{metrics['buy_hold_return']:.2%}")
        c4.metric("Max drawdown", f"{metrics['max_drawdown']:.2%}")

        st.subheader(f"{label} — daily close")
        st.line_chart(prices[["Close"]], height=300)
        st.subheader("Strategy equity vs. buy and hold")
        st.line_chart(result[["Strategy Equity", "Buy & Hold Equity"]], height=300)
        st.subheader("Moving averages")
        st.line_chart(result[["Close", "Fast SMA", "Slow SMA"]], height=300)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Sharpe ratio (annualized)", f"{metrics['sharpe_ratio']:.2f}")
        m2.metric("Annualized volatility", f"{metrics['annualized_volatility']:.2%}")
        m3.metric("CAGR", f"{metrics['cagr']:.2%}")
        m4.metric("Position changes", f"{int(metrics['trade_count'])}")
        st.caption(f"Fair comparison window: {metrics['comparison_start']} – {metrics['comparison_end']} ({int(metrics['comparison_bars'])} candles). Costs include fees and estimated slippage.")
        st.metric("Buy & Hold max drawdown", f"{metrics['buy_hold_max_drawdown']:.2%}")

        st.subheader("Latest data")
        st.dataframe(result.tail(20).sort_index(ascending=False), use_container_width=True)
        csv = result.to_csv().encode("utf-8")
        st.download_button("Download backtest CSV", data=csv, file_name=f"crypto_radar_{symbol.lower()}_backtest.csv", mime="text/csv")

        with st.expander("How to read this backtest"):
            st.markdown("""
            - The strategy is long-only: it holds the asset when the fast simple moving average is above the slow one.
            - Signals are shifted by one day to reduce look-ahead bias.
            - Fees are a simplified estimate; spread, slippage, taxes, funding, and real execution are not modeled.
            - Historical performance does not predict future results. This app does not place trades or connect to exchange accounts.
            """)

        with st.expander("🧾 Execution-cost stress test", expanded=False):
            st.write("Keep the same SMA signals and historical dates, then compare the result if fees and estimated slippage were 1×, 2×, or 4× the sidebar assumptions.")
            try:
                cost_stress = compare_execution_cost_scenarios(
                    prices, fast_window, slow_window, fee_pct=fee_pct, slippage_pct=slippage_pct
                )
                st.dataframe(cost_stress.round(3), use_container_width=True, hide_index=True)
                st.download_button(
                    "Download execution-cost stress test (CSV)",
                    data=cost_stress.to_csv(index=False).encode("utf-8"),
                    file_name=f"execution_cost_stress_{symbol.lower()}.csv",
                    mime="text/csv",
                )
                if cost_stress["Excess vs Buy & Hold (pp)"].iloc[-1] < 0:
                    st.warning("Under the 4× cost assumption, the strategy underperformed Buy & Hold on this historical window.")
                st.caption("Cost multipliers are illustrative, not live exchange quotes. Cumulative cost is the sum of modeled per-change charges, not a full accounting statement. Higher costs can materially change historical results; this is not a forecast.")
            except ValueError as error:
                st.info(f"Cost stress test is not available for this history: {error}")


    st.divider()
    st.subheader("🧪 SMA parameter lab — train vs. test")
    st.write("Compare several moving-average settings on an earlier training period and a later holdout period. The test period is chronological and is not used to choose settings.")
    if len(prices) >= 20:
        max_slow_for_lab = max(5, int(len(prices) * 0.5))
        candidate_configs = [(3, 5), (5, 10), (5, 15), (10, 30), (20, 50), (20, 100), (50, 150)]
        lab_configs = [(fast, slow) for fast, slow in candidate_configs if fast < slow and slow <= max_slow_for_lab]
        if not lab_configs:
            lab_configs = [(2, 3)]
        try:
            comparison = compare_sma_parameter_sets(
                prices, lab_configs, train_fraction=0.7,
                fee_pct=fee_pct, slippage_pct=slippage_pct,
            )
            st.dataframe(comparison.round(2), use_container_width=True, hide_index=True)
            st.download_button(
                "Download SMA parameter comparison (CSV)",
                data=comparison.to_csv(index=False).encode("utf-8"),
                file_name=f"sma_parameter_lab_{symbol.lower()}.csv",
                mime="text/csv",
            )
            st.caption("Sorted by test-period excess return versus Buy & Hold. This is a historical comparison, not a forecast; choosing the top row after looking at test results would introduce selection bias.")
        except ValueError as error:
            st.info(f"Parameter comparison is not available for this history: {error}")
    else:
        st.info("At least 20 valid daily price bars are needed for the parameter lab.")


    st.divider()
    st.subheader("🔁 Walk-forward SMA lab")
    st.write("Choose SMA settings using past candles only, then test them on the next unseen block. Repeat with expanding training history and non-overlapping test blocks.")
    wf_fold_count = st.slider("Walk-forward test periods", min_value=2, max_value=6, value=3, step=1, help="More periods means shorter unseen test blocks. This is not a guarantee of stronger evidence.")
    if len(prices) >= 120:
        wf_candidates = [(3, 5), (5, 10), (5, 15), (10, 30), (20, 50), (20, 100), (50, 150)]
        wf_initial_train = max(90, len(prices) // 2)
        wf_configs = [(fast, slow) for fast, slow in wf_candidates if slow < wf_initial_train]
        try:
            wf_table = walk_forward_sma_evaluation(
                prices, wf_configs, n_folds=wf_fold_count,
                fee_pct=fee_pct, slippage_pct=slippage_pct,
            )
            st.dataframe(wf_table.round(2), use_container_width=True, hide_index=True)

            st.markdown("**Return by unseen test period (%)**")
            wf_chart = wf_table.set_index("Fold")[["Test return (%)", "Test Buy & Hold (%)"]].rename(
                columns={"Test return (%)": "SMA strategy", "Test Buy & Hold (%)": "Buy & Hold"}
            )
            st.bar_chart(wf_chart, x_label="Walk-forward test period", y_label="Return (%)")
            st.markdown("**Strategy advantage by period (percentage points)**")
            st.bar_chart(
                wf_table.set_index("Fold")[["Test excess vs Buy & Hold (pp)"]].rename(
                    columns={"Test excess vs Buy & Hold (pp)": "Strategy minus Buy & Hold"}
                ),
                x_label="Walk-forward test period",
                y_label="Excess return (pp)",
            )
            winning_folds = int((wf_table["Test excess vs Buy & Hold (pp)"] > 0).sum())
            st.caption(
                f"Strategy beat Buy & Hold in {winning_folds} of {len(wf_table)} held-out periods. "
                "A positive bar indicates outperformance, not necessarily a profit."
            )
            wf_return = (1 + wf_table["Test return (%)"] / 100).prod() - 1
            wf_hold = (1 + wf_table["Test Buy & Hold (%)"] / 100).prod() - 1
            w1, w2, w3 = st.columns(3)
            w1.metric("Combined out-of-sample return", f"{wf_return:.2%}")
            w2.metric("Combined Buy & Hold return", f"{wf_hold:.2%}")
            w3.metric("Out-of-sample excess", f"{(wf_return - wf_hold) * 100:+.2f} pp")
            st.markdown("**Strategy stability — descriptive diagnostics**")
            wf_stability, wf_frequency = summarize_walk_forward_stability(wf_table)
            s1, s2, s3, s4 = st.columns(4)
            s1.metric("Profitable test periods", f"{wf_stability['profitable_folds']} / {wf_stability['fold_count']}")
            s2.metric("Beat Buy & Hold", f"{wf_stability['outperforming_folds']} / {wf_stability['fold_count']}")
            s3.metric("Worst test return", f"{wf_stability['worst_fold_return_pct']:+.2f}%")
            s4.metric("Return range", f"{wf_stability['return_range_pp']:.2f} pp")
            st.caption(
                f"Best test return: {wf_stability['best_fold_return_pct']:+.2f}%. "
                f"Standard deviation across test-period returns: {wf_stability['return_std_pp']:.2f} pp. "
                "A wide range suggests results differ considerably between periods."
            )
            st.markdown("**How often each SMA pair was selected**")
            wf_frequency = wf_frequency.copy()
            wf_frequency["SMA pair"] = (
                wf_frequency["Selected fast SMA"].astype(str) + " / "
                + wf_frequency["Selected slow SMA"].astype(str)
            )
            st.bar_chart(wf_frequency.set_index("SMA pair")[["Folds selected"]],
                         x_label="Fast / slow SMA", y_label="Test periods selected")
            st.caption(
                f"{wf_stability['distinct_sma_pairs']} different SMA pair(s) were selected. "
                f"These are descriptive statistics from only {wf_fold_count} historical test periods, "
                "not a reliability score, statistical significance test, or future forecast."
            )
            st.download_button(
                "Download SMA selection frequencies (CSV)",
                data=wf_frequency.to_csv(index=False).encode("utf-8"),
                file_name=f"walk_forward_sma_frequency_{symbol.lower()}.csv",
                mime="text/csv",
            )
            st.download_button(
                "Download walk-forward results (CSV)",
                data=wf_table.to_csv(index=False).encode("utf-8"),
                file_name=f"walk_forward_{symbol.lower()}.csv",
                mime="text/csv",
            )
            st.caption(f"{wf_fold_count} chronological, non-overlapping test blocks. Each fold selects the highest net training return using only earlier candles; signals have a one-bar lag. Results include estimated costs. Repeatedly changing candidates after seeing these results can still overfit.")
            if "DEMO DATA" in source_label:
                st.warning("Walk-forward results use demonstration prices, not actual market history.")
        except ValueError as error:
            st.info(f"Walk-forward lab is not available: {error}")
    else:
        st.info("Choose a longer history (at least 120 valid daily bars) to run walk-forward testing.")


    st.divider()
    with st.expander("🌍 Compare walk-forward results across crypto assets", expanded=False):
        st.write("Apply the same history length, SMA candidate rules, number of test periods, fees and slippage to selected assets. Each asset chooses SMA settings from its own past.")
        comparison_assets = st.multiselect(
            "Assets to compare", options=list(SYMBOLS.keys()),
            default=list(SYMBOLS.keys())[:3],
            key="wf_compare_assets",
        )
        if st.button("Run cross-asset comparison", key="run_wf_asset_comparison"):
            asset_rows = []
            for asset_name in comparison_assets:
                asset_symbol = SYMBOLS[asset_name]
                asset_prices, asset_source = load_market_prices(asset_symbol, period)
                valid_count = len(asset_prices[["Close"]].dropna())
                asset_initial_train = max(90, valid_count // 2)
                asset_configs = [
                    (fast, slow) for fast, slow in
                    [(3, 5), (5, 10), (5, 15), (10, 30), (20, 50), (20, 100), (50, 150)]
                    if slow < asset_initial_train
                ]
                try:
                    asset_folds = walk_forward_sma_evaluation(
                        asset_prices, asset_configs, n_folds=wf_fold_count,
                        fee_pct=fee_pct, slippage_pct=slippage_pct,
                    )
                    asset_stability, _ = summarize_walk_forward_stability(asset_folds)
                    asset_strategy = (1 + asset_folds["Test return (%)"] / 100).prod() - 1
                    asset_hold = (1 + asset_folds["Test Buy & Hold (%)"] / 100).prod() - 1
                    asset_rows.append({
                        "Asset": asset_name,
                        "Data source": "DEMO" if "DEMO DATA" in asset_source else "Yahoo Finance",
                        "Test start": asset_folds["Test start"].iloc[0],
                        "Test end": asset_folds["Test end"].iloc[-1],
                        "Out-of-sample return (%)": asset_strategy * 100,
                        "Buy & Hold (%)": asset_hold * 100,
                        "Excess return (pp)": (asset_strategy - asset_hold) * 100,
                        "Profitable periods": asset_stability["profitable_folds"],
                        "Periods beating Buy & Hold": asset_stability["outperforming_folds"],
                        "Test periods": wf_fold_count,
                    })
                except ValueError as error:
                    st.info(f"{asset_name}: unavailable — {error}")
            if asset_rows:
                asset_comparison = pd.DataFrame(asset_rows)
                st.dataframe(asset_comparison.round(2), hide_index=True, use_container_width=True)
                st.download_button(
                    "Download cross-asset comparison (CSV)",
                    data=asset_comparison.to_csv(index=False).encode("utf-8"),
                    file_name="walk_forward_asset_comparison.csv",
                    mime="text/csv",
                )
                if (asset_comparison["Data source"] == "DEMO").any():
                    st.warning("One or more assets use generated DEMO prices. Do not treat those rows as real market evidence.")
                if asset_comparison["Test start"].nunique() > 1 or asset_comparison["Test end"].nunique() > 1:
                    st.warning("Assets have different test date ranges. Compare returns cautiously; identical history selections do not guarantee identical dates.")
                st.caption("Results are historical, not forecasts. Each asset is independently fitted using past prices; the table is not a portfolio backtest.")
            elif not comparison_assets:
                st.info("Select at least one asset to compare.")

with paper_tab:
    st.subheader("Signal-driven Paper Trading")
    st.write("Simulate historical SMA signals with virtual cash. This does not place orders or connect to an exchange.")
    paper_cash = st.number_input("Paper trading starting cash (USD)", min_value=0.0, max_value=1_000_000_000.0, value=10000.0, step=500.0, key="paper_starting_cash")
    if fast_window >= slow_window:
        st.warning("Set Fast SMA below Slow SMA in the sidebar.")
    else:
        paper_equity, paper_trades, paper_metrics = simulate_sma_paper_trades(prices, fast_window, slow_window, paper_cash, fee_pct, slippage_pct)
        pc1, pc2, pc3, pc4 = st.columns(4)
        pc1.metric("Final virtual equity", f"${paper_metrics['final_equity']:,.2f}")
        pc2.metric("Profit / loss", f"${paper_metrics['profit_loss']:,.2f}", f"{paper_metrics['return_pct']:+.2f}%")
        pc3.metric("Max drawdown", f"{paper_metrics['max_drawdown']:.2%}")
        pc4.metric("Simulated trades", f"{int(paper_metrics['trade_count'])}")
        b1, b2, b3 = st.columns(3)
        b1.metric("Buy & Hold final value", f"${paper_metrics['buy_hold_final_equity']:,.2f}")
        b2.metric("Buy & Hold return", f"{paper_metrics['buy_hold_return_pct']:+.2f}%")
        b3.metric("Strategy vs. Buy & Hold", f"{paper_metrics['excess_return_pct']:+.2f} pp",
                  help="Difference between strategy return and buy-and-hold return, in percentage points.")
        st.subheader("Virtual strategy vs. buy and hold")
        st.line_chart(paper_equity[["Equity", "Buy & Hold Equity"]], height=300)
        st.caption(f"Buy & Hold maximum drawdown: {paper_metrics['buy_hold_max_drawdown']:.2%}. Both curves start with the same virtual cash and use the same selected history.")
        st.subheader("Simulated trade journal")
        st.dataframe(paper_trades, use_container_width=True, hide_index=True)
        st.download_button("Download paper-trading journal (CSV)", data=paper_trades.to_csv(index=False).encode("utf-8"), file_name=f"paper_trades_{symbol.lower()}.csv", mime="text/csv")
        st.download_button("Download paper equity curve (CSV)", data=paper_equity.to_csv().encode("utf-8"), file_name=f"paper_equity_{symbol.lower()}.csv", mime="text/csv")
        st.caption("Historical simulation is not a live forward-looking paper account. Execution is approximated from daily closes.")

with income_tab:
    st.subheader("Explore hypothetical passive-income scenarios")
    st.write("Estimate how rewards and changes in an asset's price could affect a virtual balance. No wallet or exchange connection is used.")
    with st.form("income_scenario_form"):
        c1, c2 = st.columns(2)
        principal = c1.number_input("Virtual starting balance (USD)", min_value=0.0, max_value=1_000_000_000.0, value=1000.0, step=100.0)
        apr_pct = c2.number_input("Assumed annual reward rate / APR (%)", min_value=0.0, max_value=1000.0, value=5.0, step=0.5)
        c3, c4 = st.columns(2)
        months = c3.slider("Duration (months)", min_value=1, max_value=60, value=12)
        fee_pct_income = c4.number_input("One-off fees (%)", min_value=0.0, max_value=99.0, value=0.0, step=0.1)
        price_change_pct = st.slider("Asset price change over the period (%)", min_value=-100, max_value=100, value=0, step=5)
        submitted = st.form_submit_button("Calculate virtual scenario")

    if submitted:
        scenario = calculate_income_scenario(principal, apr_pct, months, price_change_pct, fee_pct_income)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Hypothetical rewards", f"${scenario['rewards']:,.2f}")
        k2.metric("Ending value", f"${scenario['ending_value']:,.2f}")
        k3.metric("Profit / loss", f"${scenario['profit_loss']:,.2f}", f"{scenario['return_pct']:+.2f}%")
        k4.metric("Assumed fees", f"${scenario['fees']:,.2f}")

        st.subheader("Stress-test: different asset-price paths")
        scenario_rows = build_scenarios(principal, apr_pct, months, fee_pct_income)
        table = pd.DataFrame(scenario_rows)
        table = table[["asset_price_change_pct", "rewards", "fees", "ending_value", "profit_loss", "return_pct"]]
        table.columns = ["Asset price change (%)", "Rewards ($)", "Fees ($)", "Ending value ($)", "Profit / loss ($)", "Return (%)"]
        st.dataframe(table.round(2), use_container_width=True, hide_index=True)
        st.caption("The table assumes price changes of -50%, -20%, 0%, and +20%. These are illustrative scenarios, not forecasts.")

    st.divider()
    st.subheader("🧭 Compare virtual crypto-income methods")
    st.write("Compare hypothetical outcomes using your own APR and fee assumptions. These values are not live yields, offers, or recommendations.")
    method_catalog = {
        "Buy and hold": "hold",
        "Native staking": "native-staking",
        "Centralized lending": "centralized-lending",
        "DeFi lending": "defi-lending",
        "Stablecoin yield": "stablecoin-yield",
    }
    research_by_id = {method["id"]: method for method in get_research_methods()}
    with st.form("income_method_comparison"):
        virtual_amount = st.number_input("Comparison balance (virtual USD)", min_value=1.0, max_value=1_000_000_000.0, value=1000.0, step=100.0, key="comparison_amount")
        comparison_months = st.slider("Comparison duration (months)", 1, 60, 12, key="comparison_months")
        volatile_change = st.slider("Volatile-asset price change (%)", -100, 100, 0, step=5, key="comparison_volatile_change")
        stable_change = st.slider("Stablecoin price change / depeg scenario (%)", -100, 20, 0, step=5, key="comparison_stable_change")
        selected_methods = st.multiselect("Methods", list(method_catalog), default=list(method_catalog), key="comparison_methods")
        st.caption("Enter illustrative APR and one-off fees for each method. Zero APR is the buy-and-hold baseline.")
        method_assumptions = []
        for method_name in selected_methods:
            if method_name == "Buy and hold":
                assumed_apr = 0.0
                st.write("**Buy and hold** — 0% yield by definition")
            else:
                assumed_apr = st.number_input(
                    f"{method_name}: assumed APR (%)", 0.0, 1000.0, 0.0,
                    step=0.5, key=f"compare_apr_{method_catalog[method_name]}"
                )
            assumed_fee = st.number_input(
                f"{method_name}: one-off fee (%)", 0.0, 99.0, 0.0,
                step=0.1, key=f"compare_fee_{method_catalog[method_name]}"
            )
            method_assumptions.append({
                "method": method_name,
                "apr_pct": assumed_apr,
                "fee_pct": assumed_fee,
                "price_change_pct": stable_change if method_name == "Stablecoin yield" else volatile_change,
            })
        compare_submitted = st.form_submit_button("Compare virtual methods")
    if compare_submitted:
        if not method_assumptions:
            st.info("Select at least one method.")
        else:
            comparison_rows = compare_income_methods(                virtual_amount, comparison_months, volatile_change, method_assumptions
            )
            st.session_state["income_latest_snapshot"] = {"version": 1, "name": "Method comparison", "kind": "comparison", "inputs": {"principal": virtual_amount, "months": comparison_months, "methods": method_assumptions}}
            comparison_table = pd.DataFrame(comparison_rows)
            st.dataframe(comparison_table.round(2), use_container_width=True, hide_index=True)
            st.bar_chart(
                comparison_table.set_index("Method")[["Virtual ending value ($)"]],
                x_label="Method", y_label="Hypothetical ending value (USD)"
            )
            st.download_button(
                "Download virtual method comparison (CSV)",
                data=comparison_table.to_csv(index=False).encode("utf-8"),
                file_name="virtual_crypto_income_methods.csv",
                mime="text/csv",
            )
            st.markdown("**Risk and withdrawal considerations (qualitative)**")
            for method_name in selected_methods:
                details = research_by_id[method_catalog[method_name]]
                with st.expander(method_name):
                    st.write(f"**How rewards arise:** {details['reward_source']}")
                    st.write(f"**Liquidity:** {details['liquidity']}")
                    st.write(f"**Main risks:** {details['key_risks']}")
                    st.write(f"**What to verify:** {details['what_to_verify']}")
            st.warning(
                "The chart is NOT risk-adjusted. It excludes defaults, slashing, smart-contract exploits, "
                "withdrawal freezes, taxes and changing reward rates. Stablecoins can depeg. "
                "A larger hypothetical ending value does not mean a safer or better investment."
            )

    st.divider()
    st.subheader("🛡️ Passive-income risk stress test")
    st.write("Explore independent hypothetical shocks and a combined worst-case illustration. This does not assign probabilities to any event.")
    with st.form("income_risk_stress"):
        stress_principal = st.number_input("Stress-test virtual balance (USD)", 1.0, 1_000_000_000.0, 1000.0, step=100.0)
        stress_months = st.slider("Stress-test duration (months)", 1, 60, 12)
        stress_method = st.selectbox("Method to stress-test", list(method_catalog))
        stress_apr = st.number_input("Assumed APR (%)", 0.0, 1000.0, 0.0, step=0.5,
                                     disabled=stress_method == "Buy and hold")
        stress_fee = st.number_input("Assumed one-off fee (%)", 0.0, 99.0, 0.0, step=0.1)
        stress_price = st.slider("Baseline asset price change (%)", -100, 100, 0, step=5)
        stress_apr_cut = st.slider("APR reduction (%)", 0, 100, 50, step=5)
        stress_price_shock = st.slider("Additional price decline (percentage points)", -100, 0, -30, step=5)
        stress_haircut = st.slider("Capital loss / unrecovered balance (%)", 0, 100, 25, step=5)
        stress_submitted = st.form_submit_button("Run virtual stress test")
    if stress_submitted:
        stress_rows = stress_test_income_methods(
            stress_principal, stress_months,
            [{
                "method": stress_method,
                "apr_pct": 0.0 if stress_method == "Buy and hold" else stress_apr,
                "fee_pct": stress_fee,
                "price_change_pct": stress_price,
            }],
            apr_cut_pct=stress_apr_cut,
            price_shock_pct=stress_price_shock,
            loss_haircut_pct=stress_haircut,
        )
        st.session_state["income_latest_snapshot"] = {"version": 1, "name": "Risk stress test", "kind": "stress", "inputs": {"principal": stress_principal, "months": stress_months, "methods": [{"method": stress_method, "apr_pct": 0.0 if stress_method == "Buy and hold" else stress_apr, "fee_pct": stress_fee, "price_change_pct": stress_price}], "apr_cut_pct": stress_apr_cut, "price_shock_pct": stress_price_shock, "loss_haircut_pct": stress_haircut}}
        stress_table = pd.DataFrame(stress_rows)
        st.dataframe(stress_table.round(2), use_container_width=True, hide_index=True)
        st.bar_chart(
            stress_table.set_index("Scenario")[["Virtual ending value ($)"]],
            x_label="Hypothetical shock", y_label="Virtual ending value (USD)"
        )
        st.download_button(
            "Download passive-income stress test (CSV)",
            data=stress_table.to_csv(index=False).encode("utf-8"),
            file_name="virtual_income_risk_stress.csv",
            mime="text/csv",
        )
        st.caption(
            "APR reduction lowers the assumed rate for the entire period. The price decline "
            "is added to the baseline price change and capped at -100%. The capital-loss haircut "
            "reduces the modeled final recoverable value after fees and price changes. "
            "Combined shocks apply all three; this is not a statistically estimated worst case."
        )
        st.warning(
            "Capital-loss percentages are illustrative, not default probabilities. "
            "Real-world losses, depegs, frozen withdrawals, and insolvency may behave differently. "
            "The model does not forecast returns or evaluate specific providers."
        )

    st.divider()
    st.subheader("💾 Saved virtual research scenarios")
    st.write("Save comparison or stress-test assumptions for this browser session, or download a JSON backup to restore later. No accounts, wallets or real assets are stored.")
    if "income_saved_snapshots" not in st.session_state:
        st.session_state["income_saved_snapshots"] = []
    latest_snapshot = st.session_state.get("income_latest_snapshot")
    if latest_snapshot:
        snapshot_name = st.text_input("Name your latest scenario", value=latest_snapshot["name"], max_chars=80, key="income_snapshot_name")
        if st.button("Save latest scenario", key="income_save_snapshot"):
            try:
                candidate = validate_income_snapshot({**latest_snapshot, "name": snapshot_name})
                if len(st.session_state["income_saved_snapshots"]) >= 30:
                    st.warning("Maximum 30 saved scenarios per session. Remove one before saving.")
                else:
                    st.session_state["income_saved_snapshots"].append(candidate)
                    st.success("Saved for this browser session. Download JSON to keep it after the session ends.")
            except ValueError as error:
                st.error(str(error))
    uploaded_income = st.file_uploader("Restore a scenario JSON file", type=["json"], key="income_snapshot_upload")
    if uploaded_income is not None and st.button("Import saved scenario", key="income_import_snapshot"):
        try:
            if uploaded_income.size > 100_000:
                raise ValueError("JSON file is too large (maximum 100 KB).")
            restored = validate_income_snapshot(json.loads(uploaded_income.getvalue().decode("utf-8")))
            if len(st.session_state["income_saved_snapshots"]) >= 30:
                raise ValueError("Maximum 30 saved scenarios per session.")
            st.session_state["income_saved_snapshots"].append(restored)
            st.success("Scenario imported. Select it below to recalculate.")
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError, TypeError) as error:
            st.error(f"Cannot import scenario: {error}")
    saved_snapshots = st.session_state["income_saved_snapshots"]
    if saved_snapshots:
        selected_index = st.selectbox(
            "Saved scenarios", range(len(saved_snapshots)),
            format_func=lambda i: f"{i + 1}. {saved_snapshots[i]['name']} ({saved_snapshots[i]['kind']})",
            key="income_selected_snapshot",
        )
        selected_snapshot = saved_snapshots[selected_index]
        st.markdown("**Research evidence for selected scenario**")
        current_evidence = selected_snapshot.get("research", {})
        with st.form("income_evidence_form"):
            evidence_source = st.text_input(
                "Source or explanation for APR and fee assumptions",
                value=current_evidence.get("assumption_source", ""), max_chars=1000
            )
            evidence_date = st.text_input(
                "Date checked (YYYY-MM-DD)",
                value=current_evidence.get("checked_on", ""), max_chars=10
            )
            evidence_withdrawal = st.text_area(
                "Withdrawal / lock-up terms",
                value=current_evidence.get("withdrawal_terms", ""), max_chars=1000
            )
            evidence_risks = st.text_area(
                "Risk notes and unknowns",
                value=current_evidence.get("risk_notes", ""), max_chars=1000
            )
            evidence_saved = st.form_submit_button("Save research notes")
        if evidence_saved:
            try:
                selected_snapshot["research"] = {
                    "assumption_source": evidence_source,
                    "checked_on": evidence_date,
                    "withdrawal_terms": evidence_withdrawal,
                    "risk_notes": evidence_risks,
                }
                saved_snapshots[selected_index] = validate_income_snapshot(selected_snapshot)
                st.success("Research notes saved for this session. Download JSON to retain them.")
            except ValueError as error:
                st.error(str(error))
        quality = assess_income_research_quality(saved_snapshots[selected_index])
        st.caption(
            f"Documentation: {quality['documented_fields']}/{quality['total_fields']} fields; "
            f"stress test: {'yes' if quality['has_stress_test'] else 'no'}. "
            "This measures documentation, not financial safety."
        )
        for warning in quality["warnings"]:
            st.warning(warning)
        st.download_button(
            "Download selected scenario (JSON)",
            data=json.dumps(selected_snapshot, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="crypto_radar_income_scenario.json",
            mime="application/json",
        )
        if st.button("Recalculate saved scenario", key="income_replay_snapshot"):
            try:
                replay_table = pd.DataFrame(evaluate_income_snapshot(selected_snapshot))
                st.dataframe(replay_table.round(2), use_container_width=True, hide_index=True)
                st.bar_chart(replay_table.set_index(
                    "Scenario" if selected_snapshot["kind"] == "stress" else "Method"
                )[["Virtual ending value ($)"]])
            except ValueError as error:
                st.error(f"Cannot recalculate scenario: {error}")
        if st.button("Remove selected scenario", key="income_delete_snapshot"):
            saved_snapshots.pop(selected_index)
            st.rerun()
    else:
        st.caption("No saved scenarios yet. Run a method comparison or risk stress test first.")
    st.caption("Session storage is temporary. Download JSON for durable local backup; imported values are validated and results are recalculated.")

    if saved_snapshots:
        st.subheader("📒 Research journal")
        st.write("Recalculate and review saved research side by side. Stress experiments include baseline and combined-shock results.")
        journal_rows = build_income_research_journal(saved_snapshots)
        journal_table = pd.DataFrame(journal_rows)
        st.dataframe(journal_table.round(2), use_container_width=True, hide_index=True)
        st.download_button(
            "Download research journal (CSV)",
            data=journal_table.to_csv(index=False).encode("utf-8"),
            file_name="crypto_radar_research_journal.csv",
            mime="text/csv",
            key="income_journal_csv",
        )
        comparable_groups = journal_table.groupby(["Starting balance ($)", "Duration (months)"], dropna=False)
        if len(comparable_groups) > 1:
            st.info("Saved scenarios use different starting balances or durations. Compare dollar results only within the same starting-balance and duration group.")
        journal_indices = st.multiselect(
            "Select saved entries to inspect assumption changes",
            range(len(saved_snapshots)),
            default=list(range(min(2, len(saved_snapshots)))),
            format_func=lambda i: f"{i + 1}. {saved_snapshots[i]['name']}",
            key="income_journal_compare_indices",
        )
        if journal_indices:
            chosen = journal_table[journal_table["Saved #"].isin([i + 1 for i in journal_indices])]
            st.dataframe(
                chosen[["Research name", "Method", "Scenario", "Starting balance ($)",
                        "Duration (months)", "Assumed APR (%)", "Asset price change (%)",
                        "Return (%)"]].round(2),
                use_container_width=True, hide_index=True,
            )
            if len(journal_indices) >= 2:
                first, second = (saved_snapshots[i] for i in journal_indices[:2])
                first_inputs, second_inputs = first["inputs"], second["inputs"]
                st.caption(
                    f"First two selected: starting balance ${first_inputs['principal']:,.2f} → "
                    f"${second_inputs['principal']:,.2f}; duration "
                    f"{first_inputs['months']} → {second_inputs['months']} months. "
                    "APR and price assumptions are shown per method in the table above."
                )
        st.markdown("**Research quality checks**")
        quality_rows = []
        for index, snapshot in enumerate(saved_snapshots, start=1):
            quality = assess_income_research_quality(snapshot)
            quality_rows.append({
                "Saved #": index,
                "Research name": quality["name"],
                "Documented fields": f"{quality['documented_fields']}/{quality['total_fields']}",
                "Includes stress test": quality["has_stress_test"],
                "Review warnings": len(quality["warnings"]),
                "Documentation status": quality["documentation_status"],
            })
        st.dataframe(pd.DataFrame(quality_rows), use_container_width=True, hide_index=True)
        st.caption("These checks identify missing research context and unusual assumptions; they are not a ranking, endorsement, or investment-risk assessment.")
        st.caption("The journal is an assumption-based research log, not historical performance tracking or a risk-adjusted ranking.")


    with st.expander("Assumptions and limitations"):
        st.markdown("""
        - The reward rate is an assumption entered by you, not a live offer or guaranteed rate.
        - Rewards are modeled with monthly compounding at a constant APR.
        - The selected asset-price change applies to the starting balance plus modeled rewards.
        - The one-off fee is deducted from the starting balance. Taxes, lock-up periods, changing rates, liquidity, stablecoin depegs, slashing, hacks, and provider/protocol failure are not modeled.
        - A positive reward rate does not prevent an overall loss if the asset price falls.
        - This calculator is for learning and virtual research only; it does not connect to wallets, stake assets, lend funds, or place trades.
        """)


with portfolio_tab:
    st.subheader("Virtual Portfolio")
    st.write("Track simulated buys, sells, reward credits, and fees. This ledger lives in the current app session; it does not connect to an exchange or wallet.")
    st.caption("All asset prices in this tab are manually entered hypothetical prices, not live market quotes.")

    if "portfolio_transactions" not in st.session_state:
        st.session_state["portfolio_transactions"] = []
    if "portfolio_starting_cash" not in st.session_state:
        st.session_state["portfolio_starting_cash"] = 10000.0
    if "portfolio_pending_restore" in st.session_state:
        pending = st.session_state.pop("portfolio_pending_restore")
        st.session_state["portfolio_transactions"] = pending["transactions"]
        st.session_state["portfolio_starting_cash"] = pending["starting_cash"]

    starting_cash = st.number_input(
        "Starting virtual cash (USD)",
        min_value=0.0,
        max_value=1_000_000_000.0,
        step=500.0,
        disabled=bool(st.session_state["portfolio_transactions"]),
        key="portfolio_starting_cash",
        help="Locked after the first ledger entry so historical accounting stays consistent.",
    )
    transactions = st.session_state["portfolio_transactions"]
    st.caption("Keep your ledger between sessions with a private JSON backup. The hosted demo does not store user ledgers in a shared server database.")
    backup = json.dumps({"starting_cash": starting_cash, "transactions": transactions}, indent=2)
    st.download_button("Download portfolio backup (JSON)", data=backup, file_name="crypto_radar_portfolio_backup.json", mime="application/json")
    uploaded_backup = st.file_uploader("Restore portfolio backup (JSON)", type=["json"], key="portfolio_backup_upload")
    if uploaded_backup is not None and st.button("Restore uploaded backup"):
        try:
            restored = json.load(uploaded_backup)
            restored_cash = float(restored["starting_cash"])
            restored_transactions = restored["transactions"]
            build_portfolio_snapshot(restored_cash, restored_transactions)
            st.session_state["portfolio_pending_restore"] = {"starting_cash": restored_cash, "transactions": restored_transactions}
            st.success("Backup validated. Applying restored portfolio...")
            st.rerun()
        except (ValueError, TypeError, KeyError, json.JSONDecodeError) as error:
            st.error(f"Could not restore backup: {error}")

    try:
        base_snapshot = build_portfolio_snapshot(starting_cash, transactions)
        held_assets = [
            str(row["asset"])
            for _, row in base_snapshot["positions"].iterrows()
        ]
        current_prices = {}
        if held_assets:
            st.markdown("**Mark-to-market prices**")
            st.caption("Enter a hypothetical current price for each held asset. The last transaction price is the initial reference, not a live quote.")
            price_cols = st.columns(min(3, len(held_assets)))
            for index, asset in enumerate(held_assets):
                last_price = float(base_snapshot["positions"].loc[base_snapshot["positions"]["asset"] == asset, "price_usd"].iloc[0])
                with price_cols[index % len(price_cols)]:
                    mark_key = f"portfolio_mark_{asset}"
                    if mark_key not in st.session_state:
                        st.session_state[mark_key] = last_price
                    current_prices[asset] = st.number_input(
                        f"{asset} price (USD)",
                        min_value=0.0,
                        max_value=1_000_000_000.0,
                        step=max(last_price * 0.01, 0.01),
                        key=mark_key,
                    )
        snapshot = build_portfolio_snapshot(starting_cash, transactions, current_prices)

        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Portfolio value", f"${snapshot['equity']:,.2f}")
        p2.metric("Virtual cash", f"${snapshot['cash']:,.2f}")
        p3.metric("Profit / loss", f"${snapshot['profit_loss']:,.2f}", f"{snapshot['return_pct']:+.2f}%")
        p4.metric("Recorded fees", f"${snapshot['total_fees']:,.2f}")

        st.subheader("Current positions")
        if snapshot["positions"].empty:
            st.info("Your virtual portfolio is empty. Add a simulated purchase or reward below to get started.")
        else:
            position_view = snapshot["positions"].copy()
            position_view.columns = ["Asset", "Quantity", "Mark price ($)", "Market value ($)"]
            st.dataframe(position_view.round(6), use_container_width=True, hide_index=True)

        st.subheader("Add a virtual transaction")
        with st.form("portfolio_transaction_form", clear_on_submit=True):
            tx_type = st.selectbox("Transaction type", ["BUY", "SELL", "REWARD", "FEE"])
            asset = st.selectbox("Asset", list(SYMBOLS.values()))
            if tx_type == "FEE":
                quantity = 0.0
                price_usd = 0.0
                st.caption("A fee-only entry records an expense in virtual cash.")
            else:
                quantity = st.number_input("Quantity (coins)", min_value=0.00000001, max_value=1_000_000_000.0, value=0.01, format="%.8f")
                price_usd = st.number_input("Transaction price per coin (USD)", min_value=0.0, max_value=1_000_000_000.0, value=100.0, step=10.0)
            fee_usd = st.number_input("Fee (USD)", min_value=0.0, max_value=1_000_000_000.0, value=0.0, step=0.1)
            tx_date = st.date_input("Transaction date")
            add_tx = st.form_submit_button("Add virtual transaction")

        if add_tx:
            candidate = {
                "date": tx_date.isoformat(),
                "type": tx_type,
                "asset": "" if tx_type == "FEE" else asset,
                "quantity": quantity,
                "price_usd": price_usd,
                "fee_usd": fee_usd,
            }
            try:
                build_portfolio_snapshot(starting_cash, transactions + [candidate], current_prices)
            except ValueError as error:
                st.error(str(error))
            else:
                st.session_state["portfolio_transactions"].append(candidate)
                st.rerun()

        st.subheader("Transaction history")
        if snapshot["ledger"].empty:
            st.caption("No transactions recorded yet.")
        else:
            ledger_view = snapshot["ledger"].copy()
            ledger_view.columns = [
                "Date", "Type", "Asset", "Quantity", "Transaction price ($)",
                "Gross value ($)", "Fee ($)", "Cash after ($)", "Units after",
            ]
            st.dataframe(ledger_view.round(6), use_container_width=True, hide_index=True)
            st.download_button(
                "Download transaction history (CSV)",
                data=snapshot["ledger"].to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_virtual_portfolio.csv",
                mime="text/csv",
            )

        if transactions and st.button("Reset virtual portfolio", type="secondary"):
            st.session_state["portfolio_transactions"] = []
            st.rerun()

        with st.expander("Accounting rules and limitations"):
            st.markdown("""
            - BUY decreases virtual cash by quantity × transaction price plus fees.
            - SELL increases cash by quantity × transaction price minus fees and cannot exceed held units.
            - REWARD adds units to holdings; it does not add cash. Its value depends on the entered mark price.
            - FEE records a standalone virtual cash expense.
            - Current valuation uses your manually entered mark prices, defaulting to the last transaction price.
            - The ledger is stored in Streamlit session state and may reset when the session ends or the app restarts.
            - This is a simplified educational ledger, not tax accounting, a broker statement, or investment advice.
            """)

    except ValueError as error:
        st.error(f"Portfolio cannot be calculated: {error}")
        st.info("Reset the virtual portfolio or review the entries to restore a valid ledger.")


with yield_tab:
    st.subheader("Crypto Yield Research")
    st.write("Compare common ways people seek crypto-related returns. This is a general risk-research catalogue, not a list of live offers or a recommendation.")
    st.warning("No live APY values are shown. Advertised rates can change quickly and do not guarantee a positive total return.")

    with st.expander("Where to verify current rates and protocol terms"):
        st.markdown("""
        - [DeFiLlama Yields](https://defillama.com/yields) — compare DeFi pool rates; inspect chain, pool composition, liquidity, and methodology.
        - [Ethereum staking documentation](https://ethereum.org/en/staking/) — primary-source overview of native ETH staking mechanics and risks.
        - [Solana staking documentation](https://solana.com/staking) — primary-source overview of SOL staking.
        - [Aave documentation](https://docs.aave.com/) — primary protocol documentation for lending markets and risk parameters.
        - [Uniswap documentation](https://docs.uniswap.org/) — primary protocol documentation for liquidity pools and impermanent-loss considerations.

        Rates are intentionally not copied into this app: providers can change them and APY figures are not directly comparable. When evaluating a rate, record the source URL, observation date/time, chain, exact pool/product, token pair, lock-up, fees, and whether incentives are included.
        """)

    st.subheader("🗂️ Research overview")
    st.write("Filter educational yield mechanisms by qualitative risk, withdrawal/liquidity type, and documentation coverage from your saved virtual research.")
    overview_rows = build_yield_research_overview(st.session_state.get("income_saved_snapshots", []))
    risk_options = ["All", *dict.fromkeys(row["General risk"] for row in overview_rows)]
    liquidity_options = ["All", *dict.fromkeys(row["Liquidity type"] for row in overview_rows)]
    o1, o2 = st.columns(2)
    overview_category = o1.selectbox("Overview category", get_categories(), key="yield_overview_category")
    overview_risk = o2.selectbox("Qualitative risk", risk_options, key="yield_overview_risk")
    o3, o4 = st.columns(2)
    overview_liquidity = o3.selectbox("Liquidity / withdrawal type", liquidity_options, key="yield_overview_liquidity")
    overview_documentation = o4.selectbox(
        "Research documentation", ["All", "No saved research", "Partially documented", "Fully documented"],
        key="yield_overview_documentation",
    )
    overview_filtered = filter_yield_research_overview(
        overview_rows, overview_category, overview_risk,
        overview_liquidity, overview_documentation,
    )
    st.caption(f"Showing {len(overview_filtered)} of {len(overview_rows)} educational mechanisms.")
    if overview_filtered:
        overview_table = pd.DataFrame(overview_filtered)
        st.dataframe(overview_table, use_container_width=True, hide_index=True)
        st.download_button(
            "Download filtered yield overview (CSV)",
            data=overview_table.to_csv(index=False).encode("utf-8"),
            file_name="crypto_radar_yield_research_overview.csv",
            mime="text/csv",
            key="yield_overview_download",
        )
    else:
        st.info("No mechanisms match these filters. Broaden your selection.")
    st.caption(
        "Risk and liquidity labels are broad educational descriptions, not measured scores or live product conditions. "
        "Documentation coverage uses only saved scenarios in this session and does not prove accuracy or safety. "
        "No live APY figures or recommendations are provided."
    )
    st.divider()

    st.subheader("📝 Research opportunity cards")
    st.write("Record a specific protocol or product for manual investigation. Entries are user-supplied notes, not verified offers.")
    if "yield_opportunity_cards" not in st.session_state:
        st.session_state["yield_opportunity_cards"] = []
    method_options = {item["id"]: item["name"] for item in get_research_methods()}
    with st.form("new_yield_opportunity"):
        card_name = st.text_input("Opportunity / product name", max_chars=100)
        card_protocol = st.text_input("Protocol or provider", max_chars=100)
        card_method = st.selectbox("Yield mechanism", list(method_options), format_func=lambda key: method_options[key])
        card_asset = st.text_input("Asset or token", max_chars=80)
        card_chain = st.text_input("Network / chain (if applicable)", max_chars=80)
        card_source = st.text_input("Primary source URL (HTTP/S)", max_chars=500)
        card_date = st.date_input("Date checked", value="today", max_value="today")
        card_has_apr = st.checkbox("Record an observed APR (optional)")
        card_apr = st.number_input("Observed APR (%)", 0.0, 1000.0, 0.0, step=0.5, disabled=not card_has_apr)
        card_rewards = st.text_area("How rewards arise", max_chars=1000)
        card_withdrawals = st.text_area("Withdrawal / lock-up conditions", max_chars=1000)
        card_risks = st.text_area("Risks and unresolved questions", max_chars=1000)
        card_submitted = st.form_submit_button("Save research card")
    if card_submitted:
        try:
            new_card = validate_opportunity_card({
                "version": 1, "name": card_name, "protocol": card_protocol,
                "method_id": card_method, "asset": card_asset, "chain": card_chain,
                "source_url": card_source, "checked_on": card_date.isoformat(),
                "observed_apr_pct": card_apr if card_has_apr else None,
                "reward_source": card_rewards, "withdrawal_terms": card_withdrawals,
                "risk_notes": card_risks,
            })
            if len(st.session_state["yield_opportunity_cards"]) >= 50:
                st.warning("Maximum 50 research cards per session.")
            else:
                st.session_state["yield_opportunity_cards"].append(new_card)
                st.success("Research card saved for this session.")
        except ValueError as error:
            st.error(str(error))
    uploaded_cards = st.file_uploader("Import research card JSON", type=["json"], key="yield_card_upload")
    if uploaded_cards is not None and st.button("Import research card", key="yield_card_import"):
        try:
            if uploaded_cards.size > 100_000:
                raise ValueError("Maximum file size is 100 KB.")
            imported_card = validate_opportunity_card(json.loads(uploaded_cards.getvalue().decode("utf-8")))
            if len(st.session_state["yield_opportunity_cards"]) >= 50:
                raise ValueError("Maximum 50 research cards per session.")
            st.session_state["yield_opportunity_cards"].append(imported_card)
            st.success("Research card imported.")
        except (ValueError, UnicodeDecodeError, TypeError) as error:
            st.error(f"Cannot import card: {error}")
    cards = st.session_state["yield_opportunity_cards"]
    if cards:
        card_table = pd.DataFrame(build_opportunity_table(cards))
        st.dataframe(card_table, use_container_width=True, hide_index=True)
        st.markdown("**🧭 Research Source Tracker — freshness and review queue**")
        st.caption("Tracks only the date you recorded for each source check. It does not open URLs, verify claims, or assess protocol safety.")
        tracker_col1, tracker_col2 = st.columns(2)
        fresh_limit = tracker_col1.number_input("Fresh for (days)", min_value=0, max_value=365, value=30, step=1, key="source_tracker_fresh_days")
        stale_limit = tracker_col2.number_input("Mark stale after (days)", min_value=1, max_value=730, value=90, step=1, key="source_tracker_stale_days")
        if stale_limit <= fresh_limit:
            st.warning("The stale threshold must be greater than the fresh threshold.")
        else:
            try:
                source_rows = build_source_review_queue(cards, fresh_days=int(fresh_limit), stale_days=int(stale_limit))
                source_summary = summarize_source_status(source_rows)
                k1, k2, k3, k4 = st.columns(4)
                k1.metric("Fresh", source_summary["Fresh"])
                k2.metric("Review due", source_summary["Review due"])
                k3.metric("Stale", source_summary["Stale"])
                k4.metric("Missing / invalid", source_summary["Missing date"] + source_summary["Invalid date"] + source_summary["Invalid card"])
                source_filter = st.selectbox(
                    "Show source status",
                    ["All", "Stale", "Review due", "Fresh", "Missing date", "Invalid date", "Invalid card"],
                    key="source_tracker_filter",
                )
                visible_source_rows = source_rows if source_filter == "All" else [row for row in source_rows if row["Status"] == source_filter]
                source_frame = pd.DataFrame(visible_source_rows)
                st.dataframe(source_frame, use_container_width=True, hide_index=True)
                st.download_button(
                    "Export source review queue (CSV)",
                    source_frame.to_csv(index=False).encode("utf-8"),
                    file_name="crypto_radar_source_review_queue.csv",
                    mime="text/csv",
                    key="source_tracker_csv",
                )
                st.caption("Fresh = checked within the fresh window; Review due = older than that window; Stale = older than the stale threshold. Recheck sources manually and update the card's Date checked field.")
            except (TypeError, ValueError) as error:
                st.error(f"Could not build source review queue: {error}")
        st.markdown("**🗒️ Research Review Notes — change history**")
        st.caption("Record what you found when manually revisiting a source. Each note preserves the subject, date, change category, previous and new details, and follow-up. Notes do not overwrite the original research card.")
        review_notes = st.session_state.setdefault("yield_research_review_notes", [])
        with st.form("research_review_note_form", clear_on_submit=True):
            review_card_index = st.selectbox(
                "Research card to review", range(len(cards)),
                format_func=lambda i: f"{cards[i]['protocol']} — {cards[i]['name']} ({cards[i]['asset']})",
                key="research_review_card",
            )
            review_date = st.date_input("Review date", value="today", max_value="today", key="research_review_date")
            review_type = st.selectbox("What changed?", sorted(CHANGE_TYPES), key="research_review_type")
            review_summary = st.text_area("Review summary (required)", max_chars=1000, key="research_review_summary")
            review_previous = st.text_area("Previous state (optional)", max_chars=1000, key="research_review_previous")
            review_new = st.text_area("New state (optional)", max_chars=1000, key="research_review_new")
            review_follow_up = st.text_area("Next action / follow-up (optional)", max_chars=1000, key="research_review_follow_up")
            review_submit = st.form_submit_button("Save review note")
        if review_submit:
            try:
                entry = build_review_note(
                    cards[review_card_index], review_date.isoformat(), review_type,
                    review_summary, review_previous, review_new, review_follow_up,
                )
                updated_notes = add_review_note(review_notes, entry)
                if len(updated_notes) == len(review_notes):
                    st.info("This exact review note is already in the journal.")
                else:
                    st.session_state["yield_research_review_notes"] = updated_notes
                    st.success("Review note saved to this session.")
                    st.rerun()
            except ValueError as error:
                st.error(f"Cannot save review note: {error}")
        if review_notes:
            review_frame = pd.DataFrame(review_notes)
            review_frame = review_frame[[
                "reviewed_on", "protocol", "opportunity", "asset", "change_type",
                "summary", "previous_state", "new_state", "follow_up", "source_url",
            ]]
            review_filter_options = ["All", *sorted(review_frame["change_type"].unique())]
            review_filter = st.selectbox("Filter review notes", review_filter_options, key="research_review_filter")
            if review_filter != "All":
                review_frame = review_frame[review_frame["change_type"] == review_filter]
            st.dataframe(review_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Export review notes (CSV)",
                review_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_research_review_notes.csv",
                mime="text/csv",
                key="research_review_csv",
            )
            st.download_button(
                "Backup review notes (JSON)",
                export_review_notes(review_notes).encode("utf-8"),
                file_name="crypto_radar_research_review_notes.json",
                mime="application/json",
                key="research_review_json",
            )
        review_upload = st.file_uploader(
            "Restore / merge review notes JSON", type=["json"], key="research_review_upload"
        )
        if review_upload is not None and st.button("Import review notes", key="research_review_import"):
            try:
                if review_upload.size > 500_000:
                    raise ValueError("Maximum file size is 500 KB.")
                payload = json.loads(review_upload.getvalue().decode("utf-8"))
                st.session_state["yield_research_review_notes"] = import_review_notes(review_notes, payload)
                st.success("Review notes imported and merged.")
                st.rerun()
            except (ValueError, UnicodeDecodeError, TypeError) as error:
                st.error(f"Cannot import review notes: {error}")
        st.markdown("**🏅 Protocol Research Scorecard — documentation completeness**")
        st.caption("Scores reflect recorded research coverage only: they do not measure protocol security, legitimacy, solvency, or investment quality.")
        try:
            scorecard_rows = build_protocol_research_scorecard(
                cards, st.session_state.get("apr_observations", [])
            )
            scorecard_frame = pd.DataFrame(scorecard_rows)
            scorecard_display = scorecard_frame.drop(columns=["Score breakdown", "Missing research"])
            st.dataframe(scorecard_display, use_container_width=True, hide_index=True)
            st.download_button(
                "Export protocol research scorecard (CSV)",
                scorecard_display.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_protocol_research_scorecard.csv",
                mime="text/csv",
                key="protocol_research_scorecard_csv",
            )
            scorecard_choice = st.selectbox(
                "Inspect missing research for a protocol",
                range(len(scorecard_rows)),
                format_func=lambda i: (
                    f"{scorecard_rows[i]['Protocol']} — {scorecard_rows[i]['Opportunity']}"
                ),
                key="protocol_scorecard_choice",
            )
            chosen_score = scorecard_rows[scorecard_choice]
            st.write(
                f"**{chosen_score['Documentation score']}/100 — "
                f"{chosen_score['Status']}**"
            )
            st.write("**Missing research:** " + (
                chosen_score["Missing research"] or "No checklist gaps detected."
            ))
            with st.expander("How the documentation score is calculated"):
                st.markdown("""
                - Protocol and product identity: 10 points
                - Yield mechanism and asset: 10 points
                - Network / chain: 10 points
                - Source URL: 15 points
                - Source freshness: 10 points (full credit through 30 days; reduced after that)
                - Reward source: 10 points
                - Withdrawal and lock-up terms: 15 points
                - Risk notes and unknowns: 15 points
                - Observed APR or dated APR history: 5 points

                This is a checklist for research completeness, not a safety score. A complete card can still describe a risky or fraudulent product; verify claims independently.
                """)
        except (TypeError, ValueError) as error:
            st.error(f"Could not build the research scorecard: {error}")
        st.download_button("Export research cards (CSV)", card_table.to_csv(index=False).encode("utf-8"),
                           file_name="crypto_radar_opportunities.csv", mime="text/csv")
        chosen_card_index = st.selectbox(
            "Select research card", range(len(cards)),
            format_func=lambda i: f"{i + 1}. {cards[i]['name']}",
            key="yield_selected_card",
        )
        chosen_card = cards[chosen_card_index]
        st.markdown("**Run a virtual income simulation from this card**")
        if chosen_card["observed_apr_pct"] is None:
            st.info("Add an observed APR to this card before simulation. It will be treated only as a manual assumption.")
        else:
            sim_col1, sim_col2 = st.columns(2)
            sim_principal = sim_col1.number_input(
                "Virtual starting balance ($)", min_value=1.0, max_value=1_000_000_000.0,
                value=1000.0, step=100.0, key="opportunity_sim_principal"
            )
            sim_months = sim_col2.number_input(
                "Simulation duration (months)", min_value=1, max_value=60,
                value=12, step=1, key="opportunity_sim_months"
            )
            sim_col3, sim_col4 = st.columns(2)
            sim_fee = sim_col3.number_input(
                "One-off fee (%)", min_value=0.0, max_value=99.0, value=0.0,
                step=0.1, key="opportunity_sim_fee"
            )
            sim_price = sim_col4.number_input(
                "Assumed asset price change (%)", min_value=-100.0, max_value=1000.0,
                value=0.0, step=5.0, key="opportunity_sim_price"
            )
            with st.expander("Stress-test assumptions"):
                shock_apr = st.slider("Relative APR reduction (%)", 0, 100, 50, key="opportunity_shock_apr")
                shock_price = st.slider("Additional asset-price shock (%)", -100, 0, -30, key="opportunity_shock_price")
                shock_loss = st.slider("Additional capital-loss haircut (%)", 0, 100, 25, key="opportunity_shock_loss")
            if st.button("Calculate virtual baseline and stress test", key="opportunity_run_simulation"):
                try:
                    baseline_snapshot, stress_snapshot = build_virtual_income_snapshots(
                        chosen_card, sim_principal, int(sim_months), sim_fee, sim_price,
                        shock_apr, shock_price, shock_loss,
                    )
                    baseline_result = evaluate_income_snapshot(baseline_snapshot)
                    stress_result = evaluate_income_snapshot(stress_snapshot)
                    st.session_state["opportunity_last_simulation"] = {
                        "card_name": chosen_card["name"],
                        "baseline": baseline_snapshot,
                        "stress": stress_snapshot,
                    }
                    st.markdown("**Baseline result**")
                    st.dataframe(pd.DataFrame(baseline_result).round(2), use_container_width=True, hide_index=True)
                    st.markdown("**Stress-test results**")
                    stress_table = pd.DataFrame(stress_result)
                    st.dataframe(stress_table.round(2), use_container_width=True, hide_index=True)
                    st.download_button(
                        "Download virtual simulation assumptions (JSON)",
                        json.dumps({"baseline": baseline_snapshot, "stress": stress_snapshot},
                                   ensure_ascii=False, indent=2).encode("utf-8"),
                        file_name="crypto_radar_opportunity_simulation.json",
                        mime="application/json",
                        key="opportunity_sim_download",
                    )
                    st.caption("Results are hypothetical calculations from manually entered assumptions, not forecasts or live provider rates.")
                except ValueError as error:
                    st.error(f"Cannot calculate simulation: {error}")
        if st.session_state.get("opportunity_last_simulation", {}).get("card_name") == chosen_card["name"]:
            if st.button("Add simulation to saved income research", key="opportunity_save_simulation"):
                saved = st.session_state.setdefault("income_saved_snapshots", [])
                last = st.session_state["opportunity_last_simulation"]
                if len(saved) + 2 > 30:
                    st.warning("The saved research limit is 30 scenarios. Remove an older entry first.")
                else:
                    saved.extend([last["baseline"], last["stress"]])
                    st.success("Baseline and stress scenarios added to this session's saved research.")
            if st.button("Save this run to experiment history", key="opportunity_save_experiment"):
                last = st.session_state.get("opportunity_last_simulation", {})
                try:
                    record = build_experiment_record(
                        last.get("card_name", ""),
                        last["baseline"],
                        last["stress"],
                    )
                    history = st.session_state.setdefault("opportunity_experiment_history", [])
                    if len(history) >= 200:
                        st.warning("Experiment history is limited to 200 runs per session. Export a backup before clearing it.")
                    else:
                        history.append(record)
                        st.success("Experiment saved to this session's history.")
                except (KeyError, ValueError) as error:
                    st.error(f"Cannot save experiment: {error}")

        quality = opportunity_card_quality(chosen_card)
        st.caption(f"Documented optional fields: {quality['complete_fields']}/{quality['total_fields']}.")
        if quality["missing"]:
            st.info("Still to research: " + "; ".join(quality["missing"]))
        st.download_button(
            "Download selected card (JSON)",
            json.dumps(chosen_card, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="crypto_radar_opportunity.json", mime="application/json",
        )
        if st.button("Remove selected card", key="yield_remove_card"):
            cards.pop(chosen_card_index)
            st.rerun()
    else:
        st.caption("No opportunity cards saved yet.")
    st.caption("Cards remain in this Streamlit session only. Export JSON for later restoration. Observed APR values are manual notes, not live data or guaranteed returns.")

    st.subheader("📊 Protocol Comparison Dashboard")
    st.caption("Compare documentation coverage and separately recorded APR, APY and TVL observations. Metrics are shown only when they match the same research card; no combined yield ranking is calculated.")
    if cards:
        try:
            comparison_rows = build_protocol_comparison(
                cards,
                st.session_state.get("apr_observations", []),
                st.session_state.get("defillama_apy_observations", []),
                st.session_state.get("defillama_pool_snapshots", []),
            )
            comparison_frame = pd.DataFrame(comparison_rows)
            asset_options = ["All", *sorted(comparison_frame["Asset"].dropna().unique())]
            mechanism_options = ["All", *sorted(comparison_frame["Mechanism"].dropna().unique())]
            compare_col1, compare_col2 = st.columns(2)
            comparison_asset = compare_col1.selectbox(
                "Dashboard asset filter", asset_options, key="protocol_dashboard_asset"
            )
            comparison_mechanism = compare_col2.selectbox(
                "Dashboard mechanism filter", mechanism_options, key="protocol_dashboard_mechanism"
            )
            if comparison_asset != "All":
                comparison_frame = comparison_frame[comparison_frame["Asset"] == comparison_asset]
            if comparison_mechanism != "All":
                comparison_frame = comparison_frame[comparison_frame["Mechanism"] == comparison_mechanism]
            st.dataframe(comparison_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Export protocol comparison (CSV)",
                comparison_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_protocol_comparison.csv",
                mime="text/csv",
                key="protocol_comparison_csv",
            )
            st.caption("APR is a manually recorded annual percentage rate. APY is provider-reported historical yield from DeFiLlama. TVL is a provider-reported pool snapshot. These are not interchangeable, and dates/sources should be checked before interpreting them.")
        except (TypeError, ValueError, KeyError) as error:
            st.error(f"Could not build protocol comparison: {error}")
    else:
        st.info("Save at least one opportunity research card to populate the comparison dashboard.")

    st.subheader("🚦 Research Change Detector")
    st.caption("Find threshold-crossing changes in saved APR, APY and TVL observations, alongside separately labelled manual review notes. This is a research triage tool, not a live monitor or safety rating.")
    detector_col1, detector_col2, detector_col3 = st.columns(3)
    detector_rate_pp = detector_col1.number_input(
        "Rate change threshold (pp)", min_value=0.0, max_value=1000.0,
        value=1.0, step=0.25, key="research_detector_rate_pp",
    )
    detector_rate_pct = detector_col2.number_input(
        "Relative rate change (%)", min_value=0.0, max_value=10000.0,
        value=20.0, step=5.0, key="research_detector_rate_pct",
    )
    detector_tvl_pct = detector_col3.number_input(
        "TVL decrease threshold (%)", min_value=0.0, max_value=100.0,
        value=20.0, step=5.0, key="research_detector_tvl_pct",
    )
    try:
        detected_changes = detect_research_changes(
            st.session_state.get("apr_observations", []),
            st.session_state.get("defillama_apy_observations", []),
            st.session_state.get("defillama_pool_snapshots", []),
            st.session_state.get("yield_research_review_notes", []),
            detector_rate_pp, detector_rate_pct, detector_tvl_pct,
        )
        if detected_changes:
            detector_frame = pd.DataFrame(detected_changes)
            detector_filter = st.selectbox(
                "Change detector filter", ["All", *sorted(detector_frame["metric"].unique())],
                key="research_detector_metric_filter",
            )
            if detector_filter != "All":
                detector_frame = detector_frame[detector_frame["metric"] == detector_filter]
            st.metric("Research items requiring review", len(detector_frame))
            detector_columns = [
                "date", "metric", "change_type", "protocol", "item", "asset",
                "previous_value", "latest_value", "change", "unit",
                "relative_change_pct", "origin", "details",
            ]
            st.dataframe(
                detector_frame[detector_columns],
                use_container_width=True, hide_index=True,
            )
            st.download_button(
                "Export detected research changes (CSV)",
                detector_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_research_changes.csv",
                mime="text/csv", key="research_change_detector_csv",
            )
            st.caption("APR/APY changes compare the two latest distinct dates for the same item (APR identity includes asset and mechanism; APY identity uses pool ID). TVL compares saved snapshots for the same pool. Review-note rows are manual observations, not automatically verified changes.")
        else:
            st.info("No changes crossed the current thresholds. Add dated observations or review notes, or adjust the thresholds.")
    except (TypeError, ValueError, KeyError) as error:
        st.error(f"Could not detect research changes: {error}")

    st.subheader("🎯 Research Priority Queue")
    st.caption("An explainable work queue combining source freshness, saved change records, and documentation gaps. The score prioritizes research tasks only; it is not a protocol safety or investment rating.")
    try:
        priority_source_rows = build_source_review_queue(cards)
        priority_score_rows = build_protocol_research_scorecard(
            cards, st.session_state.get("apr_observations", [])
        )
        priority_change_rows = detect_research_changes(
            st.session_state.get("apr_observations", []),
            st.session_state.get("defillama_apy_observations", []),
            st.session_state.get("defillama_pool_snapshots", []),
            st.session_state.get("yield_research_review_notes", []),
        )
        priority_rows = build_research_priority_queue(
            cards, priority_source_rows, priority_change_rows, priority_score_rows
        )
        if priority_rows:
            priority_frame = pd.DataFrame(priority_rows)
            priority_filter = st.selectbox(
                "Priority filter", ["All", "High", "Medium", "Low", "No immediate flag"],
                key="research_priority_filter",
            )
            if priority_filter != "All":
                priority_frame = priority_frame[priority_frame["Priority"] == priority_filter]
            p1, p2, p3 = st.columns(3)
            p1.metric("High priority", int((priority_frame["Priority"] == "High").sum()))
            p2.metric("Medium priority", int((priority_frame["Priority"] == "Medium").sum()))
            p3.metric("Items shown", len(priority_frame))
            st.dataframe(priority_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Export research priority queue (CSV)",
                priority_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_research_priority_queue.csv",
                mime="text/csv", key="research_priority_queue_csv",
            )
            st.caption("Priority points are transparent workflow weights: stale source 30; due/missing/invalid source 20; detected or manual change records 15–30; documentation gaps up to 25; sparse documentation +10. Scores are capped at 100 and are not probabilities.")
        else:
            st.info("Add opportunity research cards to create a follow-up queue.")
    except (TypeError, ValueError, KeyError) as error:
        st.error(f"Could not build research priority queue: {error}")

    st.subheader("💾 Research Data Backup & Restore")
    st.caption("Create one portable JSON backup containing your research cards, APR/APY observations, pool history, review notes, experiment history, and saved income scenarios.")
    try:
        backup_payload = export_research_backup(st.session_state)
        backup_bytes = json.dumps(backup_payload, ensure_ascii=False, indent=2).encode("utf-8")
        st.download_button(
            "Download complete research backup (JSON)",
            data=backup_bytes,
            file_name="crypto_radar_research_backup.json",
            mime="application/json",
            key="complete_research_backup_download",
        )
        st.caption(f"Backup size: {len(backup_bytes):,} bytes. Supported collections: {len(backup_payload['collections'])}. SHA-256: {backup_payload['checksum']['value']}")
    except (TypeError, ValueError) as error:
        st.error(f"Could not create research backup: {error}")

    uploaded_research_backup = st.file_uploader(
        "Upload complete research backup (JSON)", type=["json"], key="complete_research_backup_upload"
    )
    if uploaded_research_backup is not None and st.button(
        "Restore complete research backup (replace current research data)",
        key="complete_research_backup_restore",
        type="primary",
    ):
        try:
            if uploaded_research_backup.size > MAX_BACKUP_BYTES:
                raise ValueError("Maximum backup size is 2 MB.")
            research_payload = json.loads(uploaded_research_backup.getvalue().decode("utf-8"))
            restored_counts = restore_research_backup(st.session_state, research_payload)
            st.success("Research data restored: " + ", ".join(
                f"{key}: {count}" for key, count in restored_counts.items()
            ))
            st.rerun()
        except (ValueError, UnicodeDecodeError, TypeError, json.JSONDecodeError) as error:
            st.error(f"Cannot restore research backup: {error}")
    st.warning("Restore replaces the supported research collections in this session. Download a fresh backup first if you need to preserve current records. This JSON backup is the durable copy on your device; Streamlit Cloud session storage may reset after a restart or redeploy.")

    st.subheader("🧹 Research Data Integrity Check")
    st.caption("Read-only diagnostics for saved research collections. The audit identifies malformed cards and APR/review records, invalid dates, exact duplicates, and conflicting APR values on the same date. It does not modify or delete records.")
    if st.button("Run research data audit", key="run_research_data_audit"):
        try:
            st.session_state["research_data_audit_result"] = audit_research_data(st.session_state)
        except (TypeError, ValueError, KeyError) as error:
            st.error(f"Research data audit could not complete: {error}")
    audit_result = st.session_state.get("research_data_audit_result")
    if audit_result:
        audit_summary = audit_result["summary"]
        ac1, ac2, ac3, ac4 = st.columns(4)
        ac1.metric("Records inspected", audit_summary["records"])
        ac2.metric("Validation errors", audit_summary["errors"])
        ac3.metric("Exact duplicates", audit_summary["duplicates"])
        ac4.metric("Warnings", audit_summary["warnings"])
        st.dataframe(
            pd.DataFrame([
                {"Collection": key, **values}
                for key, values in audit_result["collections"].items()
            ]),
            use_container_width=True, hide_index=True,
        )
        if audit_result["findings"]:
            findings_frame = pd.DataFrame(audit_result["findings"])
            st.dataframe(findings_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Download integrity audit findings (CSV)",
                findings_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_research_integrity_audit.csv",
                mime="text/csv", key="research_integrity_audit_csv",
            )
        else:
            st.success("No integrity issues were detected in the inspected records.")
        st.caption("A conflicting APR observation may reflect a genuine source update or inconsistent capture; review the original source before changing anything. An audit warning is not a protocol safety assessment.")

    st.subheader("📊 Research Data Quality Dashboard")
    st.caption("Transparent completeness and source-freshness diagnostics for saved research cards. Completeness covers network, reward source, withdrawal terms, and risk notes. APR is optional and is not counted as a missing field.")
    quality_fresh_col, quality_stale_col = st.columns(2)
    quality_fresh_days = quality_fresh_col.number_input(
        "Treat source as fresh for (days)", min_value=0, max_value=365,
        value=30, step=1, key="quality_fresh_days",
    )
    quality_stale_days = quality_stale_col.number_input(
        "Treat source as stale after (days)", min_value=1, max_value=730,
        value=90, step=1, key="quality_stale_days",
    )
    if quality_stale_days <= quality_fresh_days:
        st.warning("The stale threshold must be greater than the fresh threshold.")
    elif st.button("Build Data Quality Dashboard", key="build_research_quality_dashboard"):
        try:
            st.session_state["research_quality_dashboard"] = build_research_quality_report(
                st.session_state, fresh_days=int(quality_fresh_days),
                stale_days=int(quality_stale_days),
            )
        except (TypeError, ValueError, KeyError) as error:
            st.error(f"Could not build Data Quality Dashboard: {error}")
    quality_report = st.session_state.get("research_quality_dashboard")
    if quality_report:
        quality_summary = quality_report["summary"]
        q1, q2, q3, q4 = st.columns(4)
        q1.metric("Opportunity cards", quality_summary["opportunity_cards"])
        q2.metric(
            "Documentation coverage",
            f'{quality_summary["documentation_completeness_pct"]:.1f}%'
            if quality_summary["documentation_completeness_pct"] is not None else "N/A",
        )
        q3.metric("Validation errors", quality_summary["errors"])
        q4.metric("Exact duplicates", quality_summary["duplicates"])
        freshness = quality_summary["source_freshness"]
        f1, f2, f3, f4 = st.columns(4)
        f1.metric("Fresh sources", freshness["Fresh"])
        f2.metric("Review due", freshness["Review due"])
        f3.metric("Stale sources", freshness["Stale"])
        f4.metric("Missing / invalid date", freshness["Missing date"] + freshness["Invalid date"] + freshness["Invalid card"])
        if quality_report["cards"]:
            st.markdown("**Documentation by opportunity**")
            quality_cards = pd.DataFrame(quality_report["cards"])
            st.dataframe(quality_cards, use_container_width=True, hide_index=True)
            st.download_button(
                "Export data quality report (CSV)",
                quality_cards.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_data_quality_cards.csv",
                mime="text/csv", key="research_quality_cards_csv",
            )
        if quality_report["sources"]:
            with st.expander("Source freshness details", expanded=False):
                source_quality_frame = pd.DataFrame(quality_report["sources"])
                st.dataframe(source_quality_frame, use_container_width=True, hide_index=True)
                st.download_button(
                    "Export source freshness (CSV)",
                    source_quality_frame.to_csv(index=False).encode("utf-8"),
                    file_name="crypto_radar_source_freshness.csv",
                    mime="text/csv", key="research_quality_sources_csv",
                )
        missing_fields = quality_summary["missing_documentation_by_field"]
        missing_frame = pd.DataFrame([
            {"Documentation field": field, "Cards missing field": count}
            for field, count in missing_fields.items()
        ])
        st.markdown("**Most common documentation gaps**")
        st.dataframe(missing_frame, use_container_width=True, hide_index=True)
        st.caption(
            "Coverage is the share of four optional documentation fields filled across valid cards. "
            "It is not a safety score. Freshness uses manually recorded check dates only; URLs are not opened or verified. "
            "The report is read-only and reflects the current Streamlit session."
        )

    st.subheader("🕰️ Research Change History")
    st.caption("Compare two complete JSON backups to see added and removed records in every supported collection. Changed records appear as a removal plus an addition; records are matched by exact content, not guessed identities.")
    diff_before = st.file_uploader("Older research backup (JSON)", type=["json"], key="research_diff_before")
    diff_after = st.file_uploader("Newer research backup (JSON)", type=["json"], key="research_diff_after")
    if st.button("Compare research backups", key="compare_research_backups"):
        try:
            if diff_before is None or diff_after is None:
                raise ValueError("Upload both the older and newer backup files.")
            if diff_before.size > MAX_BACKUP_BYTES or diff_after.size > MAX_BACKUP_BYTES:
                raise ValueError("Each backup must be no larger than 2 MB.")
            before_payload = json.loads(diff_before.getvalue().decode("utf-8"))
            after_payload = json.loads(diff_after.getvalue().decode("utf-8"))
            st.session_state["research_backup_diff_result"] = compare_research_backups(before_payload, after_payload)
        except (ValueError, UnicodeDecodeError, TypeError, json.JSONDecodeError) as error:
            st.error(f"Cannot compare research backups: {error}")
    diff_result = st.session_state.get("research_backup_diff_result")
    if diff_result:
        diff_summary = diff_result["summary"]
        dc1, dc2, dc3 = st.columns(3)
        dc1.metric("Added records", diff_summary["added"])
        dc2.metric("Removed records", diff_summary["removed"])
        dc3.metric("Unchanged records", diff_summary["unchanged"])
        diff_collections = pd.DataFrame([
            {"Collection": key, **values} for key, values in diff_result["collections"].items()
        ])
        st.dataframe(diff_collections, use_container_width=True, hide_index=True)
        if diff_result["differences"]:
            diff_frame = pd.DataFrame(diff_result["differences"])
            st.dataframe(diff_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Download research change history (CSV)",
                diff_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_research_change_history.csv",
                mime="text/csv", key="research_backup_diff_csv",
            )
        else:
            st.success("The two backups contain identical research records.")
    st.caption("Comparison is read-only. It does not merge, restore, or modify either backup. Each file is limited to 2 MB.")

    st.subheader("🗂️ Research Portfolio")
    st.caption("One consolidated inventory of saved opportunities, source freshness, documentation coverage, priority, detected changes, and manual review history. This is a research-management view, not a safety or investment ranking.")
    try:
        portfolio_source_rows = build_source_review_queue(cards)
        portfolio_score_rows = build_protocol_research_scorecard(
            cards, st.session_state.get("apr_observations", [])
        )
        portfolio_change_rows = detect_research_changes(
            st.session_state.get("apr_observations", []),
            st.session_state.get("defillama_apy_observations", []),
            st.session_state.get("defillama_pool_snapshots", []),
            st.session_state.get("yield_research_review_notes", []),
        )
        portfolio_priority_rows = build_research_priority_queue(
            cards, portfolio_source_rows, portfolio_change_rows, portfolio_score_rows
        )
        portfolio_rows = build_research_portfolio(
            cards, portfolio_source_rows, portfolio_score_rows,
            portfolio_priority_rows, portfolio_change_rows,
            st.session_state.get("yield_research_review_notes", []),
        )
        if portfolio_rows:
            portfolio_summary = summarize_research_portfolio(portfolio_rows)
            pc1, pc2, pc3, pc4 = st.columns(4)
            pc1.metric("Research cards", portfolio_summary["total"])
            pc2.metric("High priority", portfolio_summary["priorities"]["High"])
            pc3.metric("Stale sources", portfolio_summary["sources"]["Stale"])
            pc4.metric("Change records", portfolio_summary["change_records"])
            portfolio_frame = pd.DataFrame(portfolio_rows)
            portfolio_status = st.selectbox(
                "Portfolio status filter",
                ["All", "High", "Medium", "Low", "No immediate flag"],
                key="research_portfolio_priority_filter",
            )
            if portfolio_status != "All":
                portfolio_frame = portfolio_frame[portfolio_frame["Priority"] == portfolio_status]
            st.dataframe(portfolio_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Export Research Portfolio (CSV)",
                portfolio_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_research_portfolio.csv",
                mime="text/csv", key="research_portfolio_csv",
            )
            st.caption(
                f"Documentation statuses: {portfolio_summary['documentation']}. "
                f"Manual review notes: {portfolio_summary['manual_review_notes']}. "
                "All data comes from saved research records in this app session."
            )
        else:
            st.info("Add opportunity research cards to create your Research Portfolio.")
    except (TypeError, ValueError, KeyError) as error:
        st.error(f"Could not build Research Portfolio: {error}")

    st.subheader("🕒 Protocol Research Timeline")
    st.caption("A chronological index of source-check dates, manually recorded APR, provider-reported APY, and pool-monitor events. Metrics remain separate; this is not a yield ranking.")
    try:
        timeline_rows = build_research_timeline(
            cards,
            st.session_state.get("apr_observations", []),
            st.session_state.get("defillama_apy_observations", []),
            st.session_state.get("defillama_pool_events", []),
        )
        if timeline_rows:
            timeline_frame = pd.DataFrame(timeline_rows)
            timeline_types = ["All", *sorted(timeline_frame["event"].dropna().unique())]
            timeline_filter = st.selectbox(
                "Timeline event filter", timeline_types, key="research_timeline_event_filter"
            )
            if timeline_filter != "All":
                timeline_frame = timeline_frame[timeline_frame["event"] == timeline_filter]
            timeline_frame = timeline_frame.sort_values(
                ["date", "event"], ascending=[False, True]
            )
            st.dataframe(
                timeline_frame[["date", "event", "protocol", "opportunity", "asset",
                                "metric", "value", "change", "details", "source"]],
                use_container_width=True, hide_index=True,
            )
            st.download_button(
                "Export research timeline (CSV)",
                timeline_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_research_timeline.csv",
                mime="text/csv",
                key="research_timeline_csv",
            )
            st.caption(f"Showing {len(timeline_frame)} timeline entries. Dates come from saved research records; missing or invalid dates are excluded.")
        else:
            st.info("No dated research records yet. Add an APR observation, fetch APY history, save a dated research card, or record a pool-monitor event.")
    except (TypeError, ValueError, KeyError) as error:
        st.error(f"Could not build research timeline: {error}")

    st.subheader("📈 Historical APR observations")
    st.write("Record manually observed rates over time. Each observation keeps its date and source; no rates are fetched automatically.")
    observations = st.session_state.setdefault("apr_observations", [])
    if cards:
        with st.form("apr_observation_form", clear_on_submit=True):
            obs_card_index = st.selectbox(
                "Opportunity to track", range(len(cards)),
                format_func=lambda i: f"{cards[i]['protocol']} — {cards[i]['name']}",
                key="apr_observation_card",
            )
            obs_card = cards[obs_card_index]
            obs_apr = st.number_input("Observed APR (%)", min_value=0.0, max_value=1000.0,
                                      value=float(obs_card["observed_apr_pct"] or 0.0), step=0.1)
            obs_date = st.date_input("Observation date", value="today", max_value="today")
            obs_source = st.text_input("Source URL", value=obs_card["source_url"], max_chars=500)
            obs_note = st.text_input("Observation notes (optional)", max_chars=500)
            obs_submit = st.form_submit_button("Save APR observation")
        if obs_submit:
            try:
                entry = build_apr_observation(
                    obs_card, obs_apr, obs_date.isoformat(), obs_source, obs_note
                )
                history = add_apr_observation(observations, entry)
                st.session_state["apr_observations"] = history
                st.success("APR observation saved to this session.")
                st.rerun()
            except ValueError as error:
                st.error(str(error))
    if observations:
        observation_frame = pd.DataFrame(observations)
        protocols = ["All", *sorted(observation_frame["protocol"].unique())]
        methods_filter = ["All", *sorted(observation_frame["method"].unique())]
        assets_filter = ["All", *sorted(observation_frame["asset"].unique())]
        f1, f2, f3 = st.columns(3)
        protocol_filter = f1.selectbox("Filter protocol", protocols, key="apr_filter_protocol")
        method_filter = f2.selectbox("Filter mechanism", methods_filter, key="apr_filter_method")
        asset_filter = f3.selectbox("Filter asset", assets_filter, key="apr_filter_asset")
        filtered_observations = filter_apr_observations(
            observations, protocol_filter, method_filter, asset_filter
        )
        st.dataframe(pd.DataFrame(filtered_observations).sort_values("observed_on", ascending=False),
                     use_container_width=True, hide_index=True)

        st.markdown("**🚨 APR change alerts**")
        st.caption("Alerts compare the two latest distinct observation dates for each opportunity, asset and mechanism. They flag unusual changes in recorded values, not verified market events.")
        threshold_col1, threshold_col2 = st.columns(2)
        min_change_pp = threshold_col1.number_input(
            "Flag change of at least (percentage points)", min_value=0.0,
            max_value=1000.0, value=1.0, step=0.25, key="apr_alert_pp"
        )
        min_relative_pct = threshold_col2.number_input(
            "Or relative change of at least (%)", min_value=0.0,
            max_value=1000.0, value=20.0, step=5.0, key="apr_alert_relative"
        )
        apr_alerts = detect_apr_changes(
            observations, min_change_pp=min_change_pp,
            min_relative_change_pct=min_relative_pct,
        )
        if apr_alerts:
            alert_frame = pd.DataFrame(apr_alerts).rename(columns={
                "card_name": "Opportunity", "protocol": "Protocol", "asset": "Asset",
                "method": "Mechanism", "previous_date": "Previous date",
                "latest_date": "Latest date", "previous_apr_pct": "Previous APR (%)",
                "latest_apr_pct": "Latest APR (%)", "change_pp": "Change (pp)",
                "relative_change_pct": "Change (%)", "direction": "Direction",
                "trigger": "Threshold triggered", "source_url": "Latest source",
            })
            st.dataframe(
                alert_frame[["Opportunity", "Protocol", "Asset", "Mechanism",
                             "Previous date", "Latest date", "Previous APR (%)",
                             "Latest APR (%)", "Change (pp)", "Change (%)",
                             "Direction", "Threshold triggered", "Latest source"]].round(3),
                use_container_width=True, hide_index=True,
            )
            st.download_button(
                "Download APR change alerts (CSV)",
                alert_frame.to_csv(index=False).encode("utf-8"),
                file_name="crypto_radar_apr_change_alerts.csv",
                mime="text/csv", key="apr_change_alerts_csv",
            )
        else:
            st.info("No changes meet the selected thresholds yet. Add more dated observations or adjust the thresholds.")

        st.markdown("**Compare several opportunities — same asset and mechanism**")
        st.caption("Only opportunities with at least two distinct observation dates are plotted. Missing dates remain gaps; they are not treated as zero APR.")
        compare_asset = st.selectbox(
            "Comparison asset", sorted(observation_frame["asset"].unique()), key="apr_compare_asset"
        )
        compare_method = st.selectbox(
            "Comparison mechanism",
            sorted(observation_frame["method"].unique()), key="apr_compare_method"
        )
        comparable_names = sorted(observation_frame[
            (observation_frame["asset"] == compare_asset)
            & (observation_frame["method"] == compare_method)
        ]["card_name"].unique())
        compare_names = st.multiselect(
            "Opportunities to compare", comparable_names,
            default=comparable_names[:min(4, len(comparable_names))],
            key="apr_compare_names",
        )
        comparison_rows = build_apr_comparison_rows(
            observations, compare_names, compare_asset, compare_method
        )
        if comparison_rows:
            comparison_frame = pd.DataFrame(comparison_rows)
            comparison_frame["observed_on"] = pd.to_datetime(comparison_frame["observed_on"])
            comparison_chart = comparison_frame.pivot(
                index="observed_on", columns="card_name", values="apr_pct"
            ).sort_index()
            st.line_chart(comparison_chart, x_label="Observation date", y_label="APR (%)")
            series_counts = comparison_frame.groupby("card_name")["observed_on"].nunique()
            st.caption("Observation counts: " + "; ".join(
                f"{name}: {count}" for name, count in series_counts.items()
            ))
            st.dataframe(
                comparison_frame[["observed_on", "card_name", "protocol", "asset", "method", "apr_pct", "source_url"]]
                .sort_values(["observed_on", "card_name"], ascending=[False, True]),
                use_container_width=True, hide_index=True,
            )
        else:
            st.info("Select opportunities with at least two observation dates for the same asset and mechanism.")
        if filtered_observations:
            chart_frame = pd.DataFrame(filtered_observations)
            chart_card = st.selectbox(
                "Chart opportunity",
                sorted(chart_frame["card_name"].unique()),
                key="apr_chart_card",
            )
            chart_data = chart_frame[chart_frame["card_name"] == chart_card].copy()
            chart_data["observed_on"] = pd.to_datetime(chart_data["observed_on"])
            chart_data = chart_data.sort_values("observed_on")
            chart_data = chart_data.drop_duplicates(subset=["observed_on"], keep="last")
            if len(chart_data) >= 2:
                st.line_chart(chart_data.set_index("observed_on")[["apr_pct"]].rename(
                    columns={"apr_pct": "Observed APR (%)"}
                ), x_label="Observation date", y_label="APR (%)")
                delta = float(chart_data["apr_pct"].iloc[-1] - chart_data["apr_pct"].iloc[0])
                st.metric("Change between first and latest observation", f"{delta:+.2f} pp")
            else:
                st.info("Add at least two observations on different dates to see a rate trend.")
        export_payload = json.dumps(
            {"version": 1, "observations": observations}, ensure_ascii=False, indent=2
        ).encode("utf-8")
        st.download_button("Download APR observation history (JSON)", export_payload,
                           file_name="crypto_radar_apr_observations.json", mime="application/json",
                           key="apr_history_json_export")
        st.download_button("Download filtered APR observations (CSV)",
                           pd.DataFrame(filtered_observations).to_csv(index=False).encode("utf-8"),
                           file_name="crypto_radar_apr_observations.csv", mime="text/csv",
                           key="apr_history_csv_export")
        if st.button("Clear APR observation history", key="clear_apr_observations"):
            st.session_state["apr_observations"] = []
            st.rerun()
    else:
        st.info("No APR observations yet. Save the first manual observation above.")
    uploaded_apr_history = st.file_uploader(
        "Import APR observation history (JSON)", type=["json"], key="apr_history_upload"
    )
    if uploaded_apr_history is not None and st.button("Import and merge APR history", key="apr_history_import"):
        try:
            if uploaded_apr_history.size > 500_000:
                raise ValueError("Maximum backup size is 500 KB.")
            payload = json.loads(uploaded_apr_history.getvalue().decode("utf-8"))
            restored = import_apr_observations(
                payload, st.session_state.get("apr_observations", [])
            )
            st.session_state["apr_observations"] = restored
            st.success(f"APR history imported. Total observations: {len(restored)}.")
            st.rerun()
        except (ValueError, UnicodeDecodeError, TypeError, json.JSONDecodeError) as error:
            st.error(f"Cannot import APR history: {error}")
    st.caption("APR history is session-only. Export JSON for backup. Rates are user-entered observations, not verified offers, live feeds, or forecasts.")
    st.divider()

    st.subheader("🔎 DeFiLlama pool catalogue")
    st.caption("Search earn pools by protocol and network. Asset symbol filtering is applied to the returned page. Results and APY values are provider-reported, not endorsements.")
    try:
        catalogue_key = st.secrets.get("DEFILLAMA_API_KEY", "")
    except Exception:
        catalogue_key = ""
    if not catalogue_key:
        st.info("The catalogue needs the same DeFiLlama API key as historical APY. Add DEFILLAMA_API_KEY in Streamlit Secrets to enable it.")
    else:
        with st.form("defillama_catalogue_form"):
            col_protocol, col_chain = st.columns(2)
            with col_protocol:
                catalogue_protocol = st.text_input("Protocol slug (optional)", placeholder="aave-v3")
            with col_chain:
                catalogue_chain = st.text_input("Network slug (optional)", placeholder="ethereum")
            col_tvl, col_page = st.columns(2)
            with col_tvl:
                catalogue_min_tvl = st.number_input("Minimum TVL (USD)", min_value=0.0, value=0.0, step=10000.0)
            with col_page:
                catalogue_page = st.number_input("Page", min_value=1, value=1, step=1)
            catalogue_submit = st.form_submit_button("Search pools")
        if catalogue_submit:
            try:
                catalogue_result = fetch_earn_pools(
                    catalogue_key, catalogue_protocol, catalogue_chain,
                    catalogue_min_tvl, int(catalogue_page), 100
                )
                st.session_state["defillama_catalogue_result"] = catalogue_result
                st.session_state["defillama_catalogue_asset_filter"] = ""
            except ValueError as error:
                st.error(str(error))
        catalogue_result = st.session_state.get("defillama_catalogue_result")
        if catalogue_result:
            catalogue_pools = catalogue_result["pools"]
            st.caption(
                f"Page {catalogue_result['page']} · {len(catalogue_pools)} pools returned"
                + (f" · {catalogue_result['total']} total" if catalogue_result.get("total") is not None else "")
            )
            asset_filter = st.text_input("Filter returned pools by asset symbol", key="defillama_catalogue_asset_filter")
            visible_pools = [
                pool for pool in catalogue_pools
                if not asset_filter.strip() or asset_filter.strip().upper() in pool["symbol"].upper()
            ]
            if visible_pools:
                catalogue_frame = pd.DataFrame(visible_pools).rename(columns={
                    "name": "Pool", "protocol": "Protocol", "chain": "Network",
                    "symbol": "Asset(s)", "tvl_usd": "TVL (USD)",
                    "apy_current_pct": "Current APY (%)", "apy_7d_pct": "7d APY (%)",
                    "apy_30d_pct": "30d APY (%)", "pool_id": "Pool ID",
                })
                st.dataframe(
                    catalogue_frame[["Pool", "Protocol", "Network", "Asset(s)", "TVL (USD)",
                                     "Current APY (%)", "7d APY (%)", "30d APY (%)", "Pool ID"]],
                    use_container_width=True, hide_index=True,
                )
                pool_choices = {f"{p['protocol']} · {p['chain']} · {p['symbol']} · {p['pool_id'][:8]}": p for p in visible_pools}
                chosen_label = st.selectbox("Choose a pool to load its APY history", list(pool_choices), key="defillama_catalogue_chosen")
                if st.button("Load selected pool history", key="defillama_catalogue_load_history"):
                    chosen_pool = pool_choices[chosen_label]
                    st.session_state["defillama_selected_pool"] = chosen_pool
                    st.success(f"Selected {chosen_pool['protocol']} · {chosen_pool['chain']} · {chosen_pool['symbol']}. Use the history loader below.")
                if st.button("Save snapshot to pool monitor", key="defillama_catalogue_save_snapshot"):
                    try:
                        chosen_pool = pool_choices[chosen_label]
                        monitor_rows = st.session_state.setdefault("defillama_pool_snapshots", [])
                        st.session_state["defillama_pool_snapshots"] = add_pool_snapshot(monitor_rows, chosen_pool)
                        st.session_state["defillama_selected_pool"] = chosen_pool
                        st.success("Pool snapshot saved. Repeat after a later catalogue search to compare observations.")
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
            else:
                st.info("No pools on this page match that asset symbol.")
            total_pages = catalogue_result.get("pages")
            if total_pages:
                st.caption(f"Catalogue pagination: page {catalogue_result['page']} of {total_pages}. Change the page number above to browse more results.")
            st.caption("Pool catalogue source: DeFiLlama API. Data is a snapshot from the time of the request.")

        st.subheader("📡 DeFiLlama pool monitor")
        st.caption("Snapshots are saved only when you click the button above. Search the catalogue again later and save another snapshot to compare changes; this is not a background or instant alert service.")
        monitor_rows = st.session_state.setdefault("defillama_pool_snapshots", [])
        if monitor_rows:
            monitor_frame = pd.DataFrame(monitor_rows).sort_values("observed_at", ascending=False)
            st.dataframe(
                monitor_frame[["observed_at", "protocol", "chain", "symbol", "apy_current_pct", "tvl_usd", "pool_id"]].rename(columns={
                    "observed_at": "Observed (UTC)", "protocol": "Protocol", "chain": "Network",
                    "symbol": "Asset(s)", "apy_current_pct": "Current APY (%)",
                    "tvl_usd": "TVL (USD)", "pool_id": "Pool ID",
                }),
                use_container_width=True, hide_index=True,
            )
            monitor_pool_labels = {}
            for row in monitor_rows:
                monitor_pool_labels[row["pool_id"]] = (
                    f'{row.get("protocol", "Unknown")} · {row.get("chain", "Unknown")} · '
                    f'{row.get("symbol", "")} · {row["pool_id"][:8]}'
                )
            monitor_pool_ids = sorted(monitor_pool_labels)
            selected_monitor_pool = st.selectbox(
                "Pool trend to inspect", monitor_pool_ids,
                format_func=lambda pool_id: monitor_pool_labels[pool_id],
                key="defillama_monitor_trend_pool",
            )
            selected_monitor_rows = [
                row for row in monitor_rows if row["pool_id"] == selected_monitor_pool
            ]
            trend_frame = pd.DataFrame(selected_monitor_rows)
            trend_frame["observed_at"] = pd.to_datetime(trend_frame["observed_at"], utc=True)
            trend_frame = trend_frame.sort_values("observed_at").set_index("observed_at")
            apy_trend = trend_frame[["apy_current_pct"]].dropna().rename(
                columns={"apy_current_pct": "Current APY (%)"}
            )
            tvl_trend = trend_frame[["tvl_usd"]].dropna().rename(
                columns={"tvl_usd": "TVL (USD)"}
            )
            if len(apy_trend) >= 2:
                st.markdown("**Saved APY trend**")
                st.line_chart(apy_trend, x_label="Observation time (UTC)", y_label="APY (%)")
            else:
                st.caption("Save at least two APY observations for this pool to display its trend.")
            if len(tvl_trend) >= 2:
                st.markdown("**Saved TVL trend**")
                st.line_chart(tvl_trend, x_label="Observation time (UTC)", y_label="TVL (USD)")
            else:
                st.caption("Save at least two TVL observations for this pool to display its trend.")
            threshold_col1, threshold_col2 = st.columns(2)
            with threshold_col1:
                monitor_apy_threshold = st.number_input("Alert if APY falls by at least (percentage points)", min_value=0.1, max_value=100.0, value=1.0, step=0.1, key="pool_monitor_apy_threshold")
            with threshold_col2:
                monitor_tvl_threshold = st.number_input("Alert if TVL falls by at least (%)", min_value=1.0, max_value=99.0, value=20.0, step=1.0, key="pool_monitor_tvl_threshold")
            try:
                monitor_alerts = detect_pool_alerts(monitor_rows, monitor_apy_threshold, monitor_tvl_threshold)
                if monitor_alerts:
                    st.warning(f"{len(monitor_alerts)} threshold alert(s) detected between the two latest saved snapshots per pool.")
                    st.dataframe(pd.DataFrame(monitor_alerts)[["pool", "type", "previous", "latest", "change", "message", "observed_at"]], use_container_width=True, hide_index=True)
                else:
                    st.success("No saved-snapshot changes crossed the selected alert thresholds.")
                event_history = st.session_state.setdefault("defillama_pool_events", [])
                if monitor_alerts and st.button("Record detected changes in event log", key="pool_events_record"):
                    st.session_state["defillama_pool_events"] = add_pool_events(event_history, monitor_alerts)
                    st.success("New pool-monitor events recorded. Duplicate events were skipped.")
                    st.rerun()
            except ValueError as error:
                st.error(str(error))
            event_history = st.session_state.setdefault("defillama_pool_events", [])
            st.markdown("**🗂️ Pool change event log**")
            if event_history:
                event_frame = pd.DataFrame(event_history).sort_values("observed_at", ascending=False)
                st.dataframe(event_frame[["observed_at", "pool", "type", "previous", "latest", "change", "message", "event_id"]], use_container_width=True, hide_index=True)
                st.download_button(
                    "Export pool events (CSV)", event_frame.to_csv(index=False).encode("utf-8"),
                    file_name="crypto_radar_pool_events.csv", mime="text/csv",
                    key="pool_events_csv",
                )
                st.download_button(
                    "Export pool events backup (JSON)", export_pool_events(event_history),
                    file_name="crypto_radar_pool_events.json", mime="application/json",
                    key="pool_events_json",
                )
                if st.button("Clear pool event log", key="pool_events_clear"):
                    st.session_state["defillama_pool_events"] = []
                    st.rerun()
            else:
                st.caption("No pool-change events recorded. Detect an alert above, then record it here.")
            uploaded_events = st.file_uploader("Import pool-event backup (JSON)", type=["json"], key="pool_events_upload")
            if uploaded_events is not None and st.button("Import and merge pool-event backup", key="pool_events_import"):
                try:
                    if uploaded_events.size > 1_000_000:
                        raise ValueError("Maximum backup size is 1 MB.")
                    event_payload = json.loads(uploaded_events.getvalue().decode("utf-8"))
                    st.session_state["defillama_pool_events"] = import_pool_events(
                        event_payload, st.session_state.get("defillama_pool_events", [])
                    )
                    st.success("Pool-event backup imported and merged.")
                    st.rerun()
                except (ValueError, UnicodeDecodeError, TypeError, json.JSONDecodeError) as error:
                    st.error(f"Cannot import pool-event backup: {error}")
            st.download_button(
                "Download pool-monitor backup (JSON)", export_pool_monitor(monitor_rows),
                file_name="crypto_radar_pool_monitor.json", mime="application/json",
                key="defillama_pool_monitor_export",
            )
            if st.button("Clear pool-monitor history", key="defillama_pool_monitor_clear"):
                st.session_state["defillama_pool_snapshots"] = []
                st.rerun()
        else:
            st.info("No pool snapshots saved yet. Choose a catalogue result and click “Save snapshot to pool monitor”.")
        uploaded_monitor = st.file_uploader("Import pool-monitor backup (JSON)", type=["json"], key="defillama_pool_monitor_upload")
        if uploaded_monitor is not None and st.button("Import and merge pool-monitor backup", key="defillama_pool_monitor_import"):
            try:
                if uploaded_monitor.size > 1_000_000:
                    raise ValueError("Maximum backup size is 1 MB.")
                monitor_payload = json.loads(uploaded_monitor.getvalue().decode("utf-8"))
                st.session_state["defillama_pool_snapshots"] = import_pool_monitor(
                    monitor_payload, st.session_state.get("defillama_pool_snapshots", [])
                )
                st.success("Pool-monitor backup imported and merged.")
                st.rerun()
            except (ValueError, UnicodeDecodeError, TypeError, json.JSONDecodeError) as error:
                st.error(f"Cannot import pool-monitor backup: {error}")
        st.caption("Monitor history is session-only. Export JSON to keep it. Alerts compare only the latest two saved snapshots for each pool; missing metrics and zero baselines are skipped. A decrease is a research signal, not proof of protocol distress.")

    st.subheader("🌐 Automatic historical APY — DeFiLlama")
    st.caption("Separate APY history (not APR). Requires a DeFiLlama API plan/key. Add DEFILLAMA_API_KEY to Streamlit Secrets; the key is never stored in this repository.")
    try:
        defillama_key = st.secrets.get("DEFILLAMA_API_KEY", "")
    except Exception:
        defillama_key = ""
    if not defillama_key:
        st.info("Automatic APY fetching is disabled until a DeFiLlama API key is configured in Streamlit Secrets. Manual APR tracking above remains available.")
    elif not cards:
        st.info("Add an opportunity research card first, then enter its DeFiLlama pool ID.")
    else:
        with st.form("defillama_apy_fetch_form"):
            apy_card_index = st.selectbox(
                "Opportunity label for this APY history", range(len(cards)),
                format_func=lambda i: f"{cards[i]['protocol']} — {cards[i]['name']}",
                key="defillama_apy_card",
            )
            selected_catalogue_pool = st.session_state.get("defillama_selected_pool", {})
            apy_pool_default = selected_catalogue_pool.get("pool_id", "")
            apy_pool_id = st.text_input("DeFiLlama pool ID (UUID)", value=apy_pool_default, max_chars=36)
            if selected_catalogue_pool:
                st.caption(f"Selected from catalogue: {selected_catalogue_pool.get('protocol')} · {selected_catalogue_pool.get('chain')} · {selected_catalogue_pool.get('symbol')}")
            apy_range = st.selectbox("History period", ["30d", "90d", "max"], index=1)
            apy_fetch_submit = st.form_submit_button("Fetch historical APY")
        if apy_fetch_submit:
            try:
                fetched_rows = fetch_apy_history(apy_pool_id, defillama_key, apy_range)
                card_for_apy = cards[apy_card_index]
                saved_rows = st.session_state.setdefault("defillama_apy_observations", [])
                known = {(row["pool_id"], row["observed_on"], row["apy_pct"]) for row in saved_rows}
                added = 0
                for row in fetched_rows:
                    row = {**row, "card_name": card_for_apy["name"], "protocol": card_for_apy["protocol"],
                           "asset": card_for_apy["asset"], "method": card_for_apy["method_id"]}
                    identity = (row["pool_id"], row["observed_on"], row["apy_pct"])
                    if identity not in known:
                        saved_rows.append(row)
                        known.add(identity)
                        added += 1
                st.success(f"Fetched {len(fetched_rows)} daily APY points; added {added} new observations to this session.")
                st.rerun()
            except ValueError as error:
                st.error(str(error))
    apy_history = st.session_state.get("defillama_apy_observations", [])
    if apy_history:
        apy_frame = pd.DataFrame(apy_history).sort_values("observed_on")
        apy_names = sorted(apy_frame["card_name"].unique())
        apy_selected = st.selectbox("APY history to chart", apy_names, key="defillama_apy_chart_name")
        apy_selected_frame = apy_frame[apy_frame["card_name"] == apy_selected].copy()
        apy_selected_frame["observed_on"] = pd.to_datetime(apy_selected_frame["observed_on"])
        apy_selected_frame = apy_selected_frame.drop_duplicates(["pool_id", "observed_on"], keep="last")
        st.line_chart(apy_selected_frame.set_index("observed_on")[["apy_pct"]].rename(
            columns={"apy_pct": "Observed APY (%)"}
        ), x_label="Date", y_label="APY (%)")
        st.dataframe(apy_selected_frame.sort_values("observed_on", ascending=False),
                     use_container_width=True, hide_index=True)
        st.download_button("Download DeFiLlama APY history (CSV)",
                           apy_frame.to_csv(index=False).encode("utf-8"),
                           file_name="crypto_radar_defillama_apy_history.csv", mime="text/csv",
                           key="defillama_apy_csv")
        st.download_button("Download DeFiLlama APY backup (JSON)",
                           json.dumps({"version": 1, "observations": apy_history}, ensure_ascii=False, indent=2).encode("utf-8"),
                           file_name="crypto_radar_defillama_apy_history.json", mime="application/json",
                           key="defillama_apy_json")
        st.caption("Provider-reported daily APY, not independently audited yield. History is session-only; export JSON for backup.")

        st.subheader("🧠 APY Research Intelligence")
        st.caption("Descriptive diagnostics from saved provider-reported daily APY history. This is not a safety score, forecast, or investment recommendation.")
        intelligence_min_points = st.number_input(
            "Minimum daily observations for threshold analysis",
            min_value=3, max_value=90, value=5, step=1,
            key="apy_intelligence_min_points",
        )
        try:
            intelligence_reports = analyze_apy_observations(
                apy_history, min_points=int(intelligence_min_points)
            )
            if intelligence_reports:
                intelligence_frame = pd.DataFrame([{
                    "Opportunity": item["name"],
                    "Protocol": item["protocol"],
                    "Asset": item["asset"],
                    "Observations": item["observations"],
                    "Latest date": item["latest_date"],
                    "Latest APY (%)": item["latest_apy_pct"],
                    "Mean APY (%)": item["mean_apy_pct"],
                    "Median APY (%)": item["median_apy_pct"],
                    "Variability (%)": item["coefficient_variation_pct"],
                    "7d change (pp)": item["change_7d_pp"],
                    "30d change (pp)": item["change_30d_pp"],
                    "Peak-to-trough (%)": item["max_peak_to_trough_pct"],
                    "Status": item["status"],
                } for item in intelligence_reports])
                st.dataframe(
                    intelligence_frame.round(3), use_container_width=True, hide_index=True
                )
                intelligence_names = {
                    f'{item["name"]} · {item["pool_id"][:12]}': item
                    for item in intelligence_reports
                }
                intelligence_choice = st.selectbox(
                    "Inspect diagnostic notes",
                    list(intelligence_names),
                    key="apy_intelligence_choice",
                )
                chosen_report = intelligence_names[intelligence_choice]
                if chosen_report["status"] == "Review signals":
                    st.warning(chosen_report["status"])
                elif chosen_report["status"] == "Insufficient history":
                    st.info(chosen_report["status"])
                else:
                    st.success(chosen_report["status"])
                for flag in chosen_report["flags"]:
                    st.write(f"• {flag}")
                st.download_button(
                    "Export APY intelligence report (CSV)",
                    intelligence_frame.to_csv(index=False).encode("utf-8"),
                    file_name="crypto_radar_apy_intelligence.csv",
                    mime="text/csv",
                    key="apy_intelligence_csv",
                )
                flag_frame = pd.DataFrame(flatten_apy_flags(intelligence_reports))
                st.download_button(
                    "Export APY diagnostic notes (CSV)",
                    flag_frame.to_csv(index=False).encode("utf-8"),
                    file_name="crypto_radar_apy_diagnostics.csv",
                    mime="text/csv",
                    key="apy_intelligence_flags_csv",
                )
            else:
                st.info("No valid APY observations are available for analysis.")
        except (TypeError, ValueError) as error:
            st.error(f"APY intelligence could not analyze the current history: {error}")

    st.subheader("🧪 Experiment history and protocol comparison")
    history = st.session_state.setdefault("opportunity_experiment_history", [])
    if history:
        history_frame = pd.DataFrame(history)
        st.dataframe(
            history_frame[[
                "recorded_at", "card_name", "method", "principal", "months",
                "apr_pct", "baseline_ending_value", "stress_ending_value",
            ]].rename(columns={
                "recorded_at": "Recorded (UTC)", "card_name": "Opportunity",
                "method": "Method", "principal": "Virtual principal ($)",
                "months": "Months", "apr_pct": "Assumed APR (%)",
                "baseline_ending_value": "Baseline ending ($)",
                "stress_ending_value": "Combined stress ending ($)",
            }).round(2),
            use_container_width=True, hide_index=True,
        )
        try:
            comparable = pd.DataFrame(compare_experiment_records(history))
            if comparable.empty:
                st.info("To compare protocols fairly, save at least two experiments with exactly the same virtual principal and duration.")
            else:
                st.markdown("**Comparable runs — grouped by identical principal and term**")
                st.dataframe(comparable.round(2), use_container_width=True, hide_index=True)
                st.download_button(
                    "Export comparable protocol results (CSV)",
                    comparable.to_csv(index=False).encode("utf-8"),
                    file_name="crypto_radar_comparable_experiments.csv",
                    mime="text/csv",
                    key="opportunity_comparison_csv",
                )
        except (TypeError, ValueError) as error:
            st.error(f"Experiment history needs attention: {error}")
        st.download_button(
            "Download full experiment history (JSON)",
            json.dumps({"version": 1, "experiments": history}, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="crypto_radar_experiment_history.json",
            mime="application/json",
            key="opportunity_history_json",
        )
        if st.button("Clear experiment history", key="clear_opportunity_history"):
            st.session_state["opportunity_experiment_history"] = []
            st.rerun()
    else:
        st.caption("No saved experiments yet. Run a card simulation, then save it to build a comparison history.")
    uploaded_history = st.file_uploader(
        "Import experiment history backup (JSON)", type=["json"], key="opportunity_history_upload"
    )
    if uploaded_history is not None and st.button("Import and merge experiment history", key="opportunity_history_import"):
        try:
            if uploaded_history.size > 500_000:
                raise ValueError("Maximum backup size is 500 KB.")
            payload = json.loads(uploaded_history.getvalue().decode("utf-8"))
            restored = import_experiment_history(
                payload, st.session_state.get("opportunity_experiment_history", [])
            )
            st.session_state["opportunity_experiment_history"] = restored
            st.success(f"History imported. Total experiments in this session: {len(restored)}.")
            st.rerun()
        except (ValueError, UnicodeDecodeError, TypeError, json.JSONDecodeError) as error:
            st.error(f"Cannot import experiment history: {error}")
    st.caption("History is stored only in this browser session. Download JSON to keep a local backup. Import merges records and skips exact duplicates; the 200-record limit still applies. Comparisons are shown only for runs with the same virtual starting balance and duration.")
    st.divider()

    category = st.selectbox("Filter by mechanism", get_categories(), key="yield_category_filter")
    methods = get_research_methods(category)
    summary = pd.DataFrame([
        {
            "Method": item["name"],
            "Category": item["category"],
            "Potential reward source": item["reward_source"],
            "Liquidity considerations": item["liquidity"],
            "General risk level": item["risk_level"],
        }
        for item in methods
    ])
    st.dataframe(summary, use_container_width=True, hide_index=True)

    if methods:
        selected_id = st.selectbox(
            "Explore risks and due-diligence questions",
            options=[item["id"] for item in methods],
            format_func=lambda method_id: next(item["name"] for item in methods if item["id"] == method_id),
            key="yield_method_detail",
        )
        selected = next(item for item in methods if item["id"] == selected_id)
        st.markdown(f"### {selected['name']}")
        st.markdown(f"**How returns may be generated:** {selected['reward_source']}")
        st.markdown(f"**Liquidity:** {selected['liquidity']}")
        st.markdown(f"**General risk level:** {selected['risk_level']}")
        st.markdown(f"**Key risks:** {selected['key_risks']}")
        st.markdown(f"**Questions to verify:** {selected['what_to_verify']}")

    with st.expander("Due-diligence checklist before considering any real product"):
        st.markdown("""
        - Identify exactly where the return comes from; do not rely on a headline APY.
        - Read withdrawal, lock-up, redemption, and fee terms.
        - Research custody, counterparty, smart-contract, oracle, and governance risks as applicable.
        - Check whether incentives are temporary and whether the underlying asset can lose value.
        - Consider what happens during a market crash, a stablecoin depeg, a platform outage, or a hack.
        - Confirm the provider's legal entity and the applicable regulatory protections in your jurisdiction.
        - Never treat this educational catalogue as a product endorsement or guaranteed-return list.
        """)

st.divider()
st.caption("Research tool only — no real funds, wallet connection, staking, lending, or trading. Not financial advice.")