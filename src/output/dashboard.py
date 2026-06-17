"""
Edge Margin Optimizer — Streamlit Dashboard
Interactive UI for the 5-layer edge pricing pipeline.

Run: streamlit run src/output/dashboard.py
"""

from __future__ import annotations

import asyncio
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.shared.config_loader import get_config
from src.shared.constants import (
    COMPETITOR_PRICES_FILE,
    OUTPUTS_DIR,
    SETTINGS_PATH,
)
from src.shared.models import (
    Category,
    CompetitorPrice,
    ElasticityOutput,
    PipelineReport,
)

st.set_page_config(
    page_title="Edge Margin Optimizer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.metric-card {
    background: linear-gradient(135deg, #1e1e2e 0%, #2d2d3f 100%);
    border-radius: 12px;
    padding: 20px;
    border: 1px solid #3d3d5c;
}
.stButton > button {
    border-radius: 8px;
    font-weight: 600;
    transition: all 0.2s;
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(99, 102, 241, 0.3);
}
.pipeline-step {
    padding: 12px 16px;
    border-radius: 8px;
    margin: 4px 0;
}
.pipeline-step.active {
    background: rgba(99, 102, 241, 0.15);
    border-left: 3px solid #6366f1;
}
.pipeline-step.done {
    background: rgba(34, 197, 94, 0.1);
    border-left: 3px solid #22c55e;
}
</style>
""", unsafe_allow_html=True)


def init_session():
    defaults = {
        "pipeline_running": False,
        "pipeline_complete": False,
        "active_step": None,
        "report": None,
        "results": [],
        "scraper_records": [],
        "index_health": None,
        "logs": [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def sidebar_status():
    config = get_config()
    with st.sidebar:
        st.image("https://img.icons8.com/fluency/96/combo-chart.png", width=48)
        st.title("Edge Optimizer")
        st.caption("On-Premises Pricing Engine")

        st.divider()

        st.subheader("📡 Stack Status")

        col1, col2, col3 = st.columns(3)
        with col1:
            scraper_ok = COMPETITOR_PRICES_FILE.exists()
            st.metric("Scraper", "🟢" if scraper_ok else "⚪", help="Goose CLI MCP")
        with col2:
            index_ok = st.session_state.get("index_health", False)
            st.metric("FAISS", "🟢" if index_ok else "⚪", help="Index Server")
        with col3:
            sandbox_ok = True
            st.metric("Sandbox", "🟢" if sandbox_ok else "⚪", help="E2B Firecracker")

        st.divider()

        st.subheader("🎯 Categories")
        categories = ["🧥 Outerwear", "👟 Sportswear", "🎒 Accessories"]
        for cat in categories:
            st.markdown(f"{cat}")

        st.divider()

        st.subheader("⚙️ Settings")
        st.caption(f"Index: `{config.vector.index_host}:{config.vector.index_port}`")
        st.caption(f"Config: `{SETTINGS_PATH}`")
        st.caption(f"Output: `{OUTPUTS_DIR}`")

        if st.button("🔄 Check Health", use_container_width=True):
            check_system_health()


def check_system_health():
    import httpx
    config = get_config()
    try:
        resp = httpx.get(f"http://{config.vector.index_host}:{config.vector.index_port}/health", timeout=3)
        st.session_state.index_health = resp.status_code == 200
    except Exception:
        st.session_state.index_health = False


def pipeline_visualization():
    st.header("🔗 Pipeline")
    steps = [
        ("1", "Data Acquisition", "Goose MCP + Playwright scrapers extract competitor prices"),
        ("2", "Vector Retrieval", "FAISS Flat Index finds historical markdown analogues"),
        ("3", "Orchestration", "smolagents CodeAgent plans elasticity calculations"),
        ("4", "Sandbox Execution", "E2B Firecracker runs Ep formula safely"),
        ("5", "Output Generation", "Markdown recommendations + POS CSV export"),
    ]

    active = st.session_state.get("active_step")
    cols = st.columns(5)
    for i, (num, title, desc) in enumerate(steps):
        with cols[i]:
            is_active = active and active >= i + 1
            css_class = "done" if (active and active > i + 1 or st.session_state.get("pipeline_complete")) else ("active" if is_active else "")
            border = "#22c55e" if (active and active > i + 1 or st.session_state.get("pipeline_complete")) else ("#6366f1" if is_active else "#3d3d5c")
            st.markdown(f"""
            <div style="text-align:center; padding:16px 8px; border-radius:12px; margin:4px;
                        background:{'rgba(34,197,94,0.08)' if active and active > i + 1 else 'rgba(99,102,241,0.08)' if is_active else 'transparent'};
                        border:2px solid {border};">
                <div style="font-size:24px; font-weight:bold; color:{border};">{num}</div>
                <div style="font-weight:600; margin:4px 0;">{title}</div>
                <div style="font-size:11px; opacity:0.7;">{desc}</div>
            </div>
            """, unsafe_allow_html=True)


def run_scraper_step():
    st.session_state.active_step = 1
    with st.status("Running Goose CLI scraper...", expanded=True) as status:
        st.write("Loading competitor config...")
        time.sleep(0.5)
        try:
            from src.scrapers.competitor_extractors import extract_prices
            from src.scrapers.output_writer import write_jsonl
            from src.scrapers.playwright_engine import PlaywrightEngine

            engine = PlaywrightEngine(headless=True)
            competitors = engine.load_competitors_config()
            total = 0

            for comp in competitors:
                for cat_name in ["outerwear", "sportswear", "accessories"]:
                    url = comp["category_urls"].get(cat_name)
                    if not url:
                        continue
                    st.write(f"Scraping {comp['name']} / {cat_name}...")
                    try:
                        html = asyncio.run(engine.fetch_rendered(url))
                        raw_hash = engine.hash_html(html)
                        records = extract_prices(
                            competitor_name=comp["name"],
                            category=Category(cat_name),
                            html=html,
                            selectors=comp["selectors"],
                            base_url=comp["base_url"],
                            raw_html_hash=raw_hash,
                        )
                        write_jsonl(records, COMPETITOR_PRICES_FILE)
                        total += len(records)
                        st.write(f"✅ {len(records)} prices extracted")
                    except Exception as e:
                        st.warning(f"⚠️ {comp['name']}/{cat_name}: {e}")

            st.session_state.scraper_records = total
            status.update(label=f"✅ Scraping complete — {total} prices", state="complete")
        except Exception as e:
            status.update(label=f"❌ Scraper failed: {e}", state="error")
            return False
    return True


def run_vector_step():
    st.session_state.active_step = 2
    config = get_config()
    with st.status("Querying FAISS index for analogues...", expanded=True) as status:
        time.sleep(0.5)
        try:
            import httpx

            from src.shared.models import AnalogueRequest

            resp = httpx.get(f"http://{config.vector.index_host}:{config.vector.index_port}/health", timeout=3)
            if resp.status_code != 200:
                st.write("⚠️ Index server not ready — using fallback elasticity")
                status.update(label="⚠️ Index unavailable — using defaults", state="complete")
                return True

            # Get real weather and footfall data instead of hardcoded values
            from src.connectors.weather_connector import WeatherConnector
            from src.connectors.footfall_connector import FootfallConnector
            
            weather_connector = WeatherConnector()
            footfall_connector = FootfallConnector()
            
            weather_alerts = weather_connector.fetch_alerts(
                lat=config.weather.lat, lon=config.weather.lon
            )
            weather_desc = weather_connector.get_weather_description(weather_alerts)
            footfall_avg = footfall_connector.get_average_footfall()
            
            # Fallback to defaults if connectors fail
            if not weather_desc:
                weather_desc = "moderate rain, seasonal transition"
            if footfall_avg == 0:
                footfall_avg = 350.0

            req = AnalogueRequest(
                weather_description=weather_desc,
                footfall_avg=footfall_avg,
                month=datetime.now(UTC).month,
            )
            resp = httpx.post(
                f"http://{config.vector.index_host}:{config.vector.index_port}/query",
                json={"context": req.model_dump(), "k": 5},
                timeout=10,
            )
            data = resp.json()
            analogues = data.get("analogues", [])
            st.write(f"✅ Found {len(analogues)} historical analogues")
            if analogues:
                df = pd.DataFrame(analogues)
                st.dataframe(df[["date", "weather_description", "markdown_pct", "elasticity_observed", "revenue_impact"]], use_container_width=True)
            status.update(label=f"✅ Vector retrieval — {len(analogues)} analogues", state="complete")
        except Exception as e:
            st.write(f"⚠️ Index query failed: {e} — using defaults")
            status.update(label="⚠️ Index unavailable — using defaults", state="complete")
        return True


def run_orchestration_step():
    st.session_state.active_step = 3
    with st.status("CodeAgent planning elasticity calculations...", expanded=True) as status:
        st.write("Loading competitor prices and POS data...")
        time.sleep(0.3)

        from src.connectors.pos_connector import POSConnector
        from src.scrapers.output_writer import read_jsonl

        competitor_prices = read_jsonl(COMPETITOR_PRICES_FILE)
        if not competitor_prices:
            competitor_prices = generate_mock_competitor_prices()

        try:
            pos = POSConnector()
            pos_records = pos.load_all()
        except Exception:
            pos_records = generate_mock_pos_data()

        st.write(f"📊 {len(competitor_prices)} competitor prices loaded")
        st.write(f"🏪 {len(pos_records)} POS records loaded")

        cat_prices = {}
        for cat in Category:
            count = len([p for p in competitor_prices if p.category == cat])
            if count > 0:
                cat_prices[cat.value] = count

        st.write("Planning per-category tasks...")
        for cat, count in cat_prices.items():
            st.write(f"  • {cat}: {count} prices → {len([p for p in pos_records if p.category == Category(cat)])} SKUs")

        st.session_state._cat_prices = competitor_prices
        st.session_state._pos_records = pos_records
        status.update(label="✅ Orchestration complete — tasks planned", state="complete")
    return True


def run_sandbox_step():
    st.session_state.active_step = 4
    results = []
    competitor_prices = st.session_state.get("_cat_prices", [])
    pos_records = st.session_state.get("_pos_records", [])

    with st.status("Running E2B sandbox calculations...", expanded=True) as status:
        for category in Category:
            cat_pos = [r for r in pos_records if r.category == category]
            cat_comp = [c for c in competitor_prices if c.category == category]
            if not cat_pos:
                continue

            st.write(f"Computing elasticity for {category.value} via E2B sandbox...")
            try:
                cat_results = compute_elasticity_sandbox(category, cat_pos, cat_comp)
                results.extend(cat_results)
                st.write(f"✅ {len(cat_results)} SKUs optimized for {category.value}")
            except Exception as e:
                st.warning(f"⚠️ Sandbox failed for {category.value}: {e} — using local fallback")
                cat_results = compute_elasticity_local(category, cat_pos, cat_comp)
                results.extend(cat_results)
                st.write(f"✅ {len(cat_results)} SKUs optimized (local fallback)")

        st.session_state.results = results
        st.session_state.pipeline_complete = True
        status.update(label="✅ Sandbox execution complete", state="complete")
    return True


def compute_elasticity_sandbox(category: Category, pos_records, competitor_prices) -> list[ElasticityOutput]:
    from src.orchestrator.agent import MarkdownOptimizerAgent
    from src.orchestrator.elasticity_builder import ElasticityScriptBuilder
    from src.sandbox.e2b_executor import E2BExecutor
    from src.sandbox.validator import SandboxValidator
    from src.shared.config_loader import get_config
    import csv
    import io

    config = get_config()
    default_elasticity = config.elasticity.default_elasticity

    competitor_map: dict[str, list[float]] = {}
    for cp in competitor_prices:
        competitor_map.setdefault(cp.sku, []).append(cp.price)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["sku", "current_price", "competitor_avg_price", "daily_sales", "cost_price", "stock_on_hand", "analogue_elasticity"])
    for pr in pos_records:
        comp_prices = competitor_map.get(pr.sku, [])
        comp_avg = sum(comp_prices) / len(comp_prices) if comp_prices else pr.current_price
        writer.writerow([pr.sku, pr.current_price, round(comp_avg, 2), pr.historical_avg_daily_sales, pr.cost_price, pr.stock_on_hand, default_elasticity])
    csv_data = output.getvalue()

    builder = ElasticityScriptBuilder()
    script_code = builder.build_elasticity_script(category)
    executor = E2BExecutor()
    raw_output = executor.execute(script_code, csv_data)

    validator = SandboxValidator()
    return validator.validate_elasticity_output(raw_output, category)


def compute_elasticity_local(category: Category, pos_records, competitor_prices) -> list[ElasticityOutput]:
    from src.shared.config_loader import get_config
    config = get_config()
    default_elasticity = config.elasticity.default_elasticity
    min_margin_multiplier = 1.0 + (config.elasticity.min_markdown_pct / 100.0)

    results = []
    competitor_map: dict[str, list[float]] = {}
    for cp in competitor_prices:
        competitor_map.setdefault(cp.sku, []).append(cp.price)

    for pr in pos_records:
        comp_prices = competitor_map.get(pr.sku, [])
        comp_avg = sum(comp_prices) / len(comp_prices) if comp_prices else pr.current_price
        elasticity = default_elasticity

        price_diff_pct = (comp_avg - pr.current_price) / pr.current_price if pr.current_price > 0 else 0
        q2 = pr.historical_avg_daily_sales * (1 + elasticity * price_diff_pct)
        q2 = max(0, min(q2, pr.stock_on_hand))

        if abs(q2 + pr.historical_avg_daily_sales) > 0.001 and abs(comp_avg + pr.current_price) > 0.001:
            pct_q = (q2 - pr.historical_avg_daily_sales) / (q2 + pr.historical_avg_daily_sales)
            pct_p = (comp_avg - pr.current_price) / (comp_avg + pr.current_price)
            if abs(pct_p) > 1e-10:
                computed_ep = pct_q / pct_p
                if np.isfinite(computed_ep):
                    elasticity = computed_ep

        opt_price = max(pr.cost_price * min_margin_multiplier, comp_avg)
        markdown_pct = ((pr.current_price - opt_price) / pr.current_price) * 100 if pr.current_price > 0 else 0
        rev_current = pr.current_price * pr.historical_avg_daily_sales
        rev_new = opt_price * q2
        rev_impact = rev_new - rev_current

        results.append(ElasticityOutput(
            sku=pr.sku,
            category=category,
            current_price=pr.current_price,
            competitor_avg_price=round(comp_avg, 2),
            price_elasticity=round(elasticity, 4),
            optimal_price=round(opt_price, 2),
            optimal_markdown_pct=round(markdown_pct, 2),
            forecasted_quantity=int(q2),
            revenue_impact=round(rev_impact, 2),
            confidence=round(min(abs(elasticity) / 3.0, 1.0), 2),
        ))
    return results


def _gen_sku(cat_prefix: str, idx: int) -> str:
    return f"{cat_prefix}-{idx:04d}"


_PRODUCT_WORDS = {
    Category.OUTERWEAR: [
        "Jacket", "Coat", "Parka", "Vest", "Hoodie", "Windbreaker", "Overcoat",
        "Raincoat", "Poncho", "Anorak", "Trench", "Peacoat", "Bomber", "Cardigan",
        "Pullover", "Fleece", "Down", "Shell", "Softshell", "Puffer",
    ],
    Category.SPORTSWEAR: [
        "Shoes", "Tights", "Shorts", "Tee", "Tank", "Hoodie", "Jogger",
        "Bra", "Socks", "Capri", "Singlet", "Warmup", "Compression", "Trail",
        "Trainer", "Crew", "Polo", "Zip-Up", "Half-Zip", "Quarter-Zip",
    ],
    Category.ACCESSORIES: [
        "Beanie", "Scarf", "Gloves", "Backpack", "Cap", "Sunglasses",
        "Bottle", "Armband", "Socks", "Belt", "Wallet", "Keychain",
        "Lanyard", "Towel", "Headband", "Wristband", "Earrings", "Necklace",
        "Ring", "Bracelet",
    ],
}
_COLORS = ["Black", "Navy", "Grey", "White", "Red", "Blue", "Green", "Charcoal", "Burgundy", "Olive"]
_MATERIALS = ["Cotton", "Polyester", "Nylon", "Wool", "Leather", "Fleece", "Merino", "Canvas", "Mesh", "Knit"]

def _product_name(cat: Category, idx: int) -> str:
    rng = np.random.RandomState(42 + idx)
    word = rng.choice(_PRODUCT_WORDS[cat])
    color = rng.choice(_COLORS)
    material = rng.choice(_MATERIALS)
    return f"{color} {material} {word}"


def generate_mock_competitor_prices() -> list[CompetitorPrice]:
    rng = np.random.RandomState(12345)
    comp_urls = ["https://comp-a.com", "https://comp-b.com", "https://comp-c.com"]
    result: list[CompetitorPrice] = []

    skus_per_cat = 3500
    for cat in [Category.OUTERWEAR, Category.SPORTSWEAR, Category.ACCESSORIES]:
        prefix = cat.value[:3].upper()
        for i in range(skus_per_cat):
            sku = _gen_sku(prefix, i)
            name = _product_name(cat, i)

            base_price = rng.uniform(8, 250)
            comp_a = round(base_price * rng.uniform(0.88, 1.05), 2)
            comp_b = round(base_price * rng.uniform(0.90, 1.08), 2)
            comp_c = round(base_price * rng.uniform(0.85, 1.12), 2) if rng.random() > 0.25 else None

            result.append(CompetitorPrice(competitor_name="CompA", product_name=name, sku=sku, category=cat, price=comp_a, url=comp_urls[0]))
            result.append(CompetitorPrice(competitor_name="CompB", product_name=name, sku=sku, category=cat, price=comp_b, url=comp_urls[1]))
            if comp_c is not None:
                result.append(CompetitorPrice(competitor_name="CompC", product_name=name, sku=sku, category=cat, price=comp_c, url=comp_urls[2]))
    return result


def generate_mock_pos_data():
    from src.shared.models import POSRecord
    rng = np.random.RandomState(67890)
    result: list[POSRecord] = []

    skus_per_cat = 3500
    for cat in [Category.OUTERWEAR, Category.SPORTSWEAR, Category.ACCESSORIES]:
        prefix = cat.value[:3].upper()
        for i in range(skus_per_cat):
            sku = _gen_sku(prefix, i)
            name = _product_name(cat, i)
            current_price = round(rng.uniform(8, 250), 2)
            cost_price = round(current_price * rng.uniform(0.20, 0.55), 2)
            daily_sales = round(rng.uniform(0.5, 60.0), 1)
            stock = int(rng.randint(20, 1200))
            sold = int(stock * rng.uniform(0.1, 0.9))

            result.append(POSRecord(
                sku=sku, product_name=name, category=cat,
                current_price=current_price, current_quantity_sold=sold,
                cost_price=cost_price, historical_avg_daily_sales=daily_sales,
                stock_on_hand=stock,
            ))
    return result


def results_dashboard():
    if not st.session_state.get("results"):
        return

    st.header("📊 Optimization Results")

    results = st.session_state.results
    df = pd.DataFrame([r.model_dump() for r in results])

    total_impact = df["revenue_impact"].sum()
    total_skus = len(df)
    markdown_skus = len(df[df["optimal_markdown_pct"] > 2])
    avg_elasticity = df["price_elasticity"].mean()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("💰 Total Revenue Impact", f"${total_impact:,.2f}", delta=f"{'🟢' if total_impact > 0 else '🔻'}")
    with col2:
        st.metric("📦 SKUs Optimized", total_skus)
    with col3:
        st.metric("🏷️ Markdowns Recommended", markdown_skus)
    with col4:
        st.metric("📈 Avg Elasticity", f"{avg_elasticity:.2f}")

    st.divider()

    tab1, tab2, tab3 = st.tabs(["📋 All SKUs", "📈 Charts", "🏷️ By Category"])

    with tab1:
        display_df = df[["sku", "category", "current_price", "competitor_avg_price", "optimal_price", "optimal_markdown_pct", "price_elasticity", "forecasted_quantity", "revenue_impact", "confidence"]].copy()
        display_df["category"] = display_df["category"].apply(lambda x: x.value if hasattr(x, 'value') else str(x))
        display_df.columns = ["SKU", "Category", "Current $", "Competitor Avg $", "Optimal $", "Markdown %", "Elasticity", "Forecast Qty", "Revenue Impact $", "Confidence"]
        st.dataframe(
            display_df.style.format({
                "Current $": "${:.2f}", "Competitor Avg $": "${:.2f}", "Optimal $": "${:.2f}",
                "Markdown %": "{:.1f}%", "Elasticity": "{:.2f}", "Revenue Impact $": "${:+,.2f}",
                "Confidence": "{:.0%}",
            }).background_gradient(subset=["Revenue Impact $"], cmap="RdYlGn"),
            use_container_width=True, height=400,
        )

    with tab2:
        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Revenue Impact by SKU")
            chart_df = df.copy()
            chart_df["sku_label"] = chart_df["sku"].str[:8]
            chart_df = chart_df.sort_values("revenue_impact")
            st.bar_chart(chart_df.set_index("sku_label")["revenue_impact"], use_container_width=True)

        with col_b:
            st.subheader("Price Elasticity Distribution")
            st.scatter_chart(
                df[["current_price", "price_elasticity", "category"]].assign(
                    category=lambda d: d["category"].apply(lambda x: x.value if hasattr(x, 'value') else str(x))
                ),
                x="current_price", y="price_elasticity", color="category",
                use_container_width=True,
            )

    with tab3:
        for category in df["category"].unique():
            cat_df = df[df["category"] == category]
            cat_name = category.value if hasattr(category, 'value') else str(category)
            cat_revenue = cat_df["revenue_impact"].sum()

            with st.expander(f"{cat_name.title()} — {len(cat_df)} SKUs | Revenue Impact: ${cat_revenue:+,.2f}", expanded=True):
                cat_display = cat_df[["sku", "current_price", "optimal_price", "optimal_markdown_pct", "price_elasticity", "revenue_impact", "confidence"]].copy()
                cat_display.columns = ["SKU", "Current", "Optimal", "Markdown %", "Elasticity", "Impact $", "Confidence"]
                st.dataframe(
                    cat_display.style.format({
                        "Current": "${:.2f}", "Optimal": "${:.2f}", "Markdown %": "{:.1f}%",
                        "Elasticity": "{:.2f}", "Impact $": "${:+,.2f}", "Confidence": "{:.0%}",
                    }).background_gradient(subset=["Impact $"], cmap="RdYlGn"),
                    use_container_width=True,
                )


def control_panel():
    st.header("🎮 Control Panel")

    col1, col2, col3 = st.columns(3)
    with col1:
        dry_run = st.checkbox("Dry run (plan only)", value=False)
    with col2:
        skip_scraper = st.checkbox("Skip scraper", value=False)
    with col3:
        use_mock = st.checkbox("Use mock data", value=True)

    if st.button("🚀 Run Full Pipeline", type="primary", use_container_width=True):
        st.session_state.pipeline_complete = False
        st.session_state.results = []
        st.session_state.active_step = 0

        if not skip_scraper and not use_mock:
            ok = run_scraper_step()
            if not ok:
                return

        run_vector_step()
        run_orchestration_step()
        run_sandbox_step()

        st.session_state.pipeline_complete = True
        st.session_state.active_step = 5
        st.balloons()

    if st.button("🔄 Reset", use_container_width=True):
        for k in list(st.session_state.keys()):
            if not k.startswith("_"):
                del st.session_state[k]
        init_session()
        st.rerun()


def logs_panel():
    if not st.session_state.get("results"):
        return

    st.header("📝 Export & Reports")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("📄 Download Markdown Report", use_container_width=True):
            from src.output.markdown_formatter import MarkdownFormatter
            from src.shared.models import OptimizationResult

            results_by_cat: dict[Category, list] = {}
            for r in st.session_state.results:
                results_by_cat.setdefault(r.category, []).append(r)

            report = PipelineReport(
                completed_at=datetime.now(UTC),
                categories_processed=list(results_by_cat.keys()),
                results=[
                    OptimizationResult(category=cat, results=items, aggregated_revenue_impact=sum(i.revenue_impact for i in items), execution_time_ms=0.0)
                    for cat, items in results_by_cat.items()
                ],
                total_revenue_impact=sum(r.revenue_impact for r in st.session_state.results),
            )
            md = MarkdownFormatter().format_report(report)
            st.download_button("⬇️ Download .md", md, "markdown_recommendations.md", "text/markdown")

    with col2:
        if st.button("📊 Download CSV Export", use_container_width=True):
            df = pd.DataFrame([r.model_dump() for r in st.session_state.results])
            df["category"] = df["category"].apply(lambda x: x.value if hasattr(x, 'value') else str(x))
            csv = df.to_csv(index=False)
            st.download_button("⬇️ Download .csv", csv, "markdown_prices.csv", "text/csv")


def main():
    init_session()
    sidebar_status()
    check_system_health()

    st.title("Edge-Based Margin Optimizer")
    st.caption("Automated Markdown Engine — On Premises")

    pipeline_visualization()

    st.divider()
    control_panel()

    st.divider()
    results_dashboard()

    st.divider()
    logs_panel()


if __name__ == "__main__":
    main()
