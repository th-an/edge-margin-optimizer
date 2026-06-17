from __future__ import annotations

from datetime import UTC, datetime

from ..shared.models import OptimizationResult, PipelineReport


class MarkdownFormatter:
    def format_report(self, report: PipelineReport) -> str:
        lines: list[str] = []
        lines.append("# Edge Margin Optimizer — Markdown Recommendations")
        lines.append(f"**Run ID:** `{report.run_id}`")
        lines.append(f"**Date:** {report.started_at.strftime('%Y-%m-%d %H:%M UTC')}")
        lines.append(f"**Total Projected Revenue Impact:** ${report.total_revenue_impact:,.2f}")
        lines.append("")
        lines.append("---")
        lines.append("")

        for opt_result in report.results:
            lines.append(f"## {opt_result.category.value.title()}")
            lines.append(f"**Category Revenue Impact:** ${opt_result.aggregated_revenue_impact:,.2f}")
            if opt_result.error:
                lines.append(f"**⚠️ Error:** {opt_result.error}")
                lines.append("")
                continue
            lines.append("")
            lines.append("| SKU | Current Price | Optimal Price | Markdown % | Elasticity | Forecast Qty | Revenue Impact | Confidence |")
            lines.append("|-----|--------------|---------------|------------|------------|-------------|----------------|------------|")

            for r in sorted(opt_result.results, key=lambda x: x.revenue_impact, reverse=True):
                direction = "🔻" if r.revenue_impact < -100 else "🟢" if r.revenue_impact > 100 else "➖"
                lines.append(
                    f"| {r.sku} | ${r.current_price:.2f} | ${r.optimal_price:.2f} | "
                    f"{r.optimal_markdown_pct:.1f}% | {r.price_elasticity:.2f} | "
                    f"{r.forecasted_quantity} | {direction} ${r.revenue_impact:,.2f} | "
                    f"{r.confidence:.0%} |"
                )
            lines.append("")

        if report.errors:
            lines.append("---")
            lines.append("## ⚠️ Errors")
            for error in report.errors:
                lines.append(f"- {error}")
            lines.append("")

        lines.append("---")
        lines.append(f"*Report generated at {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}*")
        return "\n".join(lines)

    def format_category_summary(self, result: OptimizationResult) -> str:
        lines = [
            f"## {result.category.value.title()} Markdown Summary",
            f"**Revenue Impact:** ${result.aggregated_revenue_impact:,.2f}",
            "",
        ]
        if result.error:
            lines.append(f"**Error:** {result.error}")
            return "\n".join(lines)

        markdowns = sorted(result.results, key=lambda x: x.optimal_markdown_pct, reverse=True)
        lines.append("### Top Recommendations")
        for r in markdowns[:10]:
            if r.optimal_markdown_pct > 0:
                lines.append(
                    f"- **{r.sku}**: Markdown {r.optimal_markdown_pct:.1f}% "
                    f"(${r.current_price:.2f} → ${r.optimal_price:.2f}), "
                    f"Projects {r.forecasted_quantity} units, Elasticity: {r.price_elasticity:.2f}"
                )
        return "\n".join(lines)
