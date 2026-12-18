#!/usr/bin/env python3
"""个股分部盈利预测与目标价计算器。

实现 equity-deep-dive 技能中的固定算法：
  1. 经营利润率季度衰减序列
  2. 分部收入 -> 经营利润桥（含半导体利润率反推校验）
  3. 净利润与 EPS
  4. 目标价区间与尾部风险压力情景
  5. 与管理层口径的倒算对账

用法：
    python eps_model.py --example
    python eps_model.py --config case.json
    python eps_model.py --config case.json --json
    python eps_model.py --template > case.json

依赖：Python 3.8+，仅标准库。
"""

import argparse
import json
import sys

DEFAULT_EXAMPLE = {
    "name": "AVGO",
    "currency": "USD",
    "unit": "亿美元",
    # 利润率衰减的起点与衰减率：OWP_0 取最新一季指引，往后每季相乘
    "opm_start": 0.66,
    "decay": 0.98,
    "decay_reason": "外购内存与机架部件占比上升、客户议价、费用摊薄空间耗尽",
    "base": {"label": "FY2026", "eps": 11.61, "pe": [28, 30]},
    "years": [
        {
            "label": "FY2027",
            "segments": {"ai": 1150, "sw": 355, "other": 180},
            "sw_margin": 0.80,
            "interest": 27,
            "tax": 0.18,
            "shares": 50.0,
            "pe": [25, 28],
            "risk_per_share": 8.40,
        },
        {
            "label": "FY2028",
            "segments": {"ai": 2300, "sw": 394, "other": 190},
            "sw_margin": 0.80,
            "interest": 26,
            "tax": 0.18,
            "shares": 50.5,
            "pe": [22, 25],
            "risk_per_share": 8.32,
        },
    ],
    "reverse": {"eps_target": 30.0, "year_index": 1},
}

SEGMENT_LABELS = {
    "ai": "核心增长分部",
    "sw": "软件/成熟分部",
    "other": "其余分部",
}


def build(config):
    """返回逐年的测算结果列表。"""
    opm0 = float(config["opm_start"])
    decay = float(config["decay"])
    results = []
    quarter_index = 0

    for year in config["years"]:
        seg = year["segments"]
        q_opms = []
        for _ in range(4):
            quarter_index += 1
            q_opms.append(opm0 * (decay ** quarter_index))
        opm_year = sum(q_opms) / 4.0

        rev = sum(float(v) for v in seg.values())
        op = rev * opm_year
        op_sw = float(seg.get("sw", 0.0)) * float(year.get("sw_margin", 0.0))
        semi_rev = rev - float(seg.get("sw", 0.0))
        op_semi = op - op_sw
        m_semi = op_semi / semi_rev if semi_rev else float("nan")

        interest = float(year.get("interest", 0.0))
        tax = float(year["tax"])
        shares = float(year["shares"])
        ni = (op - interest) * (1.0 - tax)
        eps = ni / shares

        pe_low, pe_high = year["pe"]
        risk = float(year.get("risk_per_share", 0.0))
        price_low, price_high = eps * pe_low, eps * pe_high

        results.append(
            {
                "label": year["label"],
                "quarters_opm": q_opms,
                "opm_year": opm_year,
                "revenue": rev,
                "op": op,
                "op_sw": op_sw,
                "op_semi": op_semi,
                "m_semi": m_semi,
                "interest": interest,
                "ni": ni,
                "eps": eps,
                "pe": [pe_low, pe_high],
                "price_normal": [price_low, price_high],
                "risk_per_share": risk,
                "price_stress": [price_low - risk, price_high - risk],
                "shares": shares,
                "tax": tax,
            }
        )

    base_eps = float(config["base"]["eps"])
    prev = base_eps
    for r in results:
        r["eps_growth"] = r["eps"] / prev - 1.0
        prev = r["eps"]
    if results:
        n = len(results)
        results[-1]["eps_cagr"] = (results[-1]["eps"] / base_eps) ** (1.0 / n) - 1.0

    for year, r in zip(config["years"], results):
        sw_margin = float(year.get("sw_margin", 0.0))
        if r["m_semi"] == r["m_semi"] and r["m_semi"] < sw_margin:
            r["warning"] = "半导体利润率低于软件分部利润率，假设可能自相矛盾"

    return results


def reverse_opm(config, results):
    """倒算达到目标 EPS 所需的整体经营利润率。"""
    spec = config.get("reverse")
    if not spec:
        return None
    r = results[int(spec["year_index"])]
    target = float(spec["eps_target"])
    need_ni = target * r["shares"]
    need_op = need_ni / (1.0 - r["tax"]) + r["interest"]
    required = need_op / r["revenue"]
    return {
        "label": r["label"],
        "eps_target": target,
        "opm_model": r["opm_year"],
        "opm_required": required,
        "gap_pp": (required - r["opm_year"]) * 100.0,
        "eps_model": r["eps"],
        "eps_gap_pct": r["eps"] / target - 1.0,
    }


def money(x):
    return f"{x:,.2f}"


def render(config, results, rev):
    out = []
    unit = config.get("unit", "亿美元")
    out.append(f"=== {config.get('name', 'CASE')} 分部盈利预测与目标价 ===")
    out.append(f"利润率衰减：起点 {config['opm_start']:.2%}，每季 × {config['decay']:.2f}")
    if config.get("decay_reason"):
        out.append(f"衰减理由：{config['decay_reason']}")
    out.append("")

    out.append("--- 季度经营利润率序列 ---")
    header = f"{'财年':<10}" + "".join(f"{'Q'+str(i+1):>10}" for i in range(4)) + f"{'年均':>12}"
    out.append(header)
    for r in results:
        row = f"{r['label']:<10}" + "".join(f"{q:>9.2%}" for q in r["quarters_opm"]) + f"{r['opm_year']:>11.2%}"
        out.append(row)
    out.append("")

    out.append("--- 分部桥 ---")
    for r in results:
        out.append(f"[{r['label']}]")
        out.append(f"  总收入            {money(r['revenue'])} {unit}")
        out.append(f"  年均经营利润率     {r['opm_year']:.2%}")
        out.append(f"  整体经营利润       {money(r['op'])} {unit}")
        out.append(f"  软件分部经营利润   {money(r['op_sw'])} {unit}")
        out.append(f"  半导体经营利润     {money(r['op_semi'])} {unit}")
        out.append(f"  半导体经营利润率   {r['m_semi']:.2%}")
        if r.get("warning"):
            out.append(f"  !! {r['warning']}")
        out.append("")

    out.append("--- EPS 与目标价 ---")
    out.append(f"{'财年':<10}{'EPS':>10}{'增速':>10}{'PE':>12}{'目标价':>18}{'压力情景':>18}")
    for r in results:
        pe = f"{r['pe'][0]:.0f}—{r['pe'][1]:.0f}"
        pn = f"{r['price_normal'][0]:.0f}—{r['price_normal'][1]:.0f}"
        ps = f"{r['price_stress'][0]:.0f}—{r['price_stress'][1]:.0f}"
        out.append(f"{r['label']:<10}{r['eps']:>10.2f}{r['eps_growth']:>9.1%}{pe:>12}{pn:>18}{ps:>18}")
    out.append("")

    base = config["base"]
    out.append(
        f"基准 {base['label']}：EPS {base['eps']:.2f}，"
        f"PE {base['pe'][0]:.0f}—{base['pe'][1]:.0f}，"
        f"目标价 {base['eps']*base['pe'][0]:.0f}—{base['eps']*base['pe'][1]:.0f}"
    )
    if results and "eps_cagr" in results[-1]:
        out.append(f"EPS 复合增速（{base['label']} → {results[-1]['label']}）：{results[-1]['eps_cagr']:.1%}")
    out.append("")

    if rev:
        out.append("--- 与管理层口径对账 ---")
        out.append(f"目标 {rev['label']} EPS：{rev['eps_target']:.2f}")
        out.append(f"我的测算 EPS：{rev['eps_model']:.2f}（低 {abs(rev['eps_gap_pct']):.1%}）")
        out.append(f"我的经营利润率：{rev['opm_model']:.2%}")
        out.append(f"实现目标所需利润率：{rev['opm_required']:.2%}（差 {rev['gap_pp']:+.2f}pt）")
        out.append("判断：该利润率水平是否能由当前成本趋势支撑；若不能，管理层口径不成立。")
        out.append("")

    out.append("--- 使用须知 ---")
    out.append("1. 目标价对应各财年末，不是短期价格。")
    out.append("2. 压力情景只扣每股损失，不乘 PE。")
    out.append("3. 倍数假设与利润率假设对结果的影响量级需分别评估，都要给理由。")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="个股分部盈利预测与目标价计算器")
    ap.add_argument("--config", help="JSON 配置文件路径")
    ap.add_argument("--example", action="store_true", help="用内置 AVGO 案例运行")
    ap.add_argument("--template", action="store_true", help="输出配置模板")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    if args.template:
        print(json.dumps(DEFAULT_EXAMPLE, ensure_ascii=False, indent=2))
        return

    if args.config:
        with open(args.config, "r", encoding="utf-8") as f:
            config = json.load(f)
    elif args.example:
        config = DEFAULT_EXAMPLE
    else:
        ap.print_help()
        return

    results = build(config)
    rev = reverse_opm(config, results)

    if args.json:
        payload = {
            "name": config.get("name"),
            "years": results,
            "base": config["base"],
            "reverse": rev,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render(config, results, rev))


if __name__ == "__main__":
    main()
