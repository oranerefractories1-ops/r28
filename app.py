import streamlit as st
import plotly.graph_objects as go
import pandas as pd
import math

st.set_page_config(page_title="Smart Investment Calculator", layout="wide", page_icon="📈")

st.markdown("""
<style>
[data-testid="stAppViewContainer"] { background: #0a0f1e; }
[data-testid="stSidebar"] { background: #111827; }
[data-testid="stSidebar"] * { color: #f1f5f9 !important; }
h1,h2,h3,h4,h5,h6,p,label,div { color: #f1f5f9; }
[data-testid="metric-container"] {
    background: #111827;
    border: 1px solid #1f2d45;
    border-radius: 12px;
    padding: 16px;
}
[data-testid="stMetricValue"] { color: #00d4aa !important; font-size: 24px !important; }
[data-testid="stMetricLabel"] { color: #64748b !important; }
[data-testid="stMetricDelta"] { color: #10b981 !important; }
div[data-baseweb="select"] > div { background: #111827 !important; border-color: #1f2d45 !important; }
.stSlider > div > div { background: #1f2d45; }
footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ─── FORMATTERS ───────────────────────────────────────────────
def fmt(n):
    n = abs(n)
    if n >= 1_00_00_000: return f"₹{n/1_00_00_000:.2f} Cr"
    if n >= 1_00_000:    return f"₹{n/1_00_000:.2f} L"
    if n >= 1_000:       return f"₹{n/1_000:.2f} K"
    return f"₹{n:,.0f}"

def fmt_full(n):
    return f"₹{int(n):,}"


# ─── CALCULATORS ──────────────────────────────────────────────
def calc_sip(monthly, rate, years):
    r = rate / 12 / 100
    data = []
    for y in range(1, years + 1):
        n = y * 12
        if r == 0:
            mat = monthly * n
        else:
            mat = monthly * (((1 + r) ** n - 1) / r) * (1 + r)
        inv = monthly * n
        data.append({"Year": y, "Invested": inv, "Gains": mat - inv, "Total Value": mat})
    final = data[-1]
    ret_pct = ((final["Total Value"] - final["Invested"]) / final["Invested"]) * 100
    return final["Invested"], final["Total Value"], final["Gains"], ret_pct, data


def calc_fd(principal, rate, years):
    data = []
    for y in range(1, years + 1):
        mat = principal * (1 + rate / 100 / 4) ** (4 * y)
        data.append({"Year": y, "Invested": principal, "Gains": mat - principal, "Total Value": mat})
    final = data[-1]
    ret_pct = ((final["Total Value"] - principal) / principal) * 100
    return principal, final["Total Value"], final["Gains"], ret_pct, data


def calc_rd(monthly, rate, years):
    i = rate / 400
    n = years * 12
    data = []
    for y in range(1, years + 1):
        ny = y * 12
        mat = sum(monthly * (1 + i) ** ((ny - m + 1) / 3) for m in range(1, ny + 1))
        inv = monthly * ny
        data.append({"Year": y, "Invested": inv, "Gains": mat - inv, "Total Value": mat})
    final = data[-1]
    ret_pct = ((final["Total Value"] - final["Invested"]) / final["Invested"]) * 100
    return final["Invested"], final["Total Value"], final["Gains"], ret_pct, data


def calc_ppf(yearly, rate, years):
    balance = 0
    data = []
    total_inv = 0
    for y in range(1, years + 1):
        balance = (balance + yearly) * (1 + rate / 100)
        total_inv = yearly * y
        data.append({"Year": y, "Invested": total_inv, "Gains": balance - total_inv, "Total Value": balance})
    final = data[-1]
    ret_pct = ((final["Total Value"] - final["Invested"]) / final["Invested"]) * 100
    return final["Invested"], final["Total Value"], final["Gains"], ret_pct, data


def calc_insurance(premium, years, fund_return, expense, age):
    if   age <= 30: mort_rate = 1.5
    elif age <= 40: mort_rate = 2.5
    elif age <= 50: mort_rate = 4.5
    else:           mort_rate = 8.0
    sum_assured = premium * 10
    mort_charge = (sum_assured * mort_rate) / 1000
    investable  = premium - mort_charge
    net_r = (fund_return - expense) / 100
    data = []
    for y in range(1, years + 1):
        if net_r == 0:
            corpus = investable * y
        else:
            corpus = investable * (((1 + net_r) ** y - 1) / net_r) * (1 + net_r)
        inv = premium * y
        data.append({"Year": y, "Invested": inv, "Gains": max(corpus - inv, 0), "Total Value": corpus})
    final = data[-1]
    ret_pct = ((final["Total Value"] - final["Invested"]) / final["Invested"]) * 100 if final["Invested"] else 0
    return final["Invested"], final["Total Value"], final["Gains"], ret_pct, sum_assured, data


def calc_mf(lumpsum, monthly_sip, cagr, years, apply_ltcg=False):
    r = cagr / 12 / 100
    n_total = years * 12
    data = []
    for y in range(1, years + 1):
        n = y * 12
        sip_val  = monthly_sip * (((1 + r) ** n - 1) / r) * (1 + r) if r > 0 else monthly_sip * n
        lump_val = lumpsum * (1 + cagr / 100) ** y
        total    = sip_val + lump_val
        inv      = lumpsum + monthly_sip * 12 * y
        data.append({"Year": y, "Invested": inv, "Gains": total - inv, "Total Value": total})
    final    = data[-1]
    gains    = final["Total Value"] - final["Invested"]
    tax      = max(0, gains - 100000) * 0.10 if apply_ltcg else 0
    post_tax = final["Total Value"] - tax
    ret_pct  = (gains / final["Invested"]) * 100 if final["Invested"] else 0
    return final["Invested"], final["Total Value"], gains, ret_pct, tax, post_tax, data


# ─── CHARTS ───────────────────────────────────────────────────
DARK = dict(paper_bgcolor="#0a0f1e", plot_bgcolor="#111827",
            font=dict(color="white", size=11), margin=dict(t=30, b=20, l=10, r=10))

def donut_chart(invested, returns):
    fig = go.Figure(go.Pie(
        labels=["Invested", "Returns"],
        values=[max(invested, 0), max(returns, 0)],
        hole=0.65,
        marker_colors=["#6366f1", "#00d4aa"],
        textinfo="percent",
        hovertemplate="%{label}: ₹%{value:,.0f}<extra></extra>"
    ))
    pct = int(returns / (invested + returns) * 100) if (invested + returns) > 0 else 0
    fig.add_annotation(text=f"<b>{pct}%</b><br>Returns", x=0.5, y=0.5,
                       font=dict(size=14, color="#00d4aa"), showarrow=False)
    fig.update_layout(**DARK, height=260, showlegend=True,
                      legend=dict(orientation="h", y=-0.1))
    return fig


def bar_chart(data):
    years  = [d["Year"] for d in data]
    inv    = [d["Invested"] for d in data]
    gains  = [d["Gains"] for d in data]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Invested", x=years, y=inv,
                         marker_color="#6366f1", hovertemplate="Year %{x}<br>Invested: ₹%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Bar(name="Gains", x=years, y=gains,
                         marker_color="#00d4aa", hovertemplate="Year %{x}<br>Gains: ₹%{y:,.0f}<extra></extra>"))
    fig.update_layout(**DARK, barmode="stack", height=260,
                      xaxis_title="Year", yaxis_title="Amount",
                      legend=dict(orientation="h", y=-0.2))
    return fig


def compare_chart(names, values):
    colors = ["#00d4aa" if v == max(values) else "#6366f1" for v in values]
    fig = go.Figure(go.Bar(
        x=values, y=names, orientation="h",
        marker_color=colors,
        text=[fmt(v) for v in values],
        textposition="outside",
        hovertemplate="%{y}: ₹%{x:,.0f}<extra></extra>"
    ))
    fig.update_layout(**DARK, height=320, xaxis_title="Maturity Value")
    fig.update_layout(margin=dict(t=20, b=20, l=10, r=80))
    return fig


# ─── SHARED RESULTS LAYOUT ────────────────────────────────────
def show_results(invested, maturity, returns, ret_pct, data, extra_info=None):
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Invested",  fmt(invested))
    c2.metric("Maturity Value",  fmt(maturity),  delta=f"+{fmt(returns)}")
    c3.metric("Total Returns",   fmt(returns))
    c4.metric("Return %",        f"{ret_pct:.1f}%")

    if extra_info:
        st.info(extra_info)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Invested vs Returns")
        st.plotly_chart(donut_chart(invested, returns), use_container_width=True)
    with col2:
        st.subheader("Year-wise Growth")
        st.plotly_chart(bar_chart(data), use_container_width=True)

    with st.expander("📋 Year-wise Breakdown Table"):
        df = pd.DataFrame(data)
        df["Invested"]    = df["Invested"].apply(fmt_full)
        df["Gains"]       = df["Gains"].apply(fmt_full)
        df["Total Value"] = df["Total Value"].apply(fmt_full)
        st.dataframe(df, use_container_width=True, hide_index=True)


# ─── PAGES ────────────────────────────────────────────────────
def page_sip():
    st.title("🏦 SIP Calculator")
    st.caption("Systematic Investment Plan — Monthly investment in mutual funds")
    col1, col2 = st.columns([1, 2])
    with col1:
        monthly = st.slider("Monthly SIP Amount (₹)", 500, 100000, 5000, 500)
        st.caption(fmt(monthly))
        rate  = st.slider("Expected Annual Return (%)", 1.0, 30.0, 12.0, 0.5)
        years = st.slider("Duration (Years)", 1, 40, 10)
        inflation = st.checkbox("Adjust for Inflation (6%)")
    invested, maturity, returns, ret_pct, data = calc_sip(monthly, rate, years)
    if inflation:
        real = maturity / (1.06 ** years)
        extra = f"💡 Real value in today's money: **{fmt(real)}** (after 6% inflation)"
    else:
        extra = f"💡 Investing ₹{monthly:,}/month for {years} years grows to **{fmt(maturity)}**"
    with col2:
        show_results(invested, maturity, returns, ret_pct, data, extra)


def page_fd():
    st.title("🏛 Fixed Deposit Calculator")
    st.caption("Bank FD — Guaranteed returns with quarterly compounding")
    col1, col2 = st.columns([1, 2])
    with col1:
        principal = st.slider("Principal Amount (₹)", 1000, 5000000, 100000, 1000)
        st.caption(fmt(principal))
        rate  = st.slider("Annual Interest Rate (%)", 1.0, 15.0, 7.0, 0.1)
        years = st.slider("Duration (Years)", 1, 10, 3)
        inflation = st.checkbox("Adjust for Inflation (6%)")
    invested, maturity, returns, ret_pct, data = calc_fd(principal, rate, years)
    if inflation:
        real  = maturity / (1.06 ** years)
        extra = f"💡 Real value in today's money: **{fmt(real)}**"
    else:
        extra = f"💡 FD of {fmt(principal)} at {rate}% for {years} years matures to **{fmt(maturity)}**"
    with col2:
        show_results(invested, maturity, returns, ret_pct, data, extra)


def page_rd():
    st.title("🔄 Recurring Deposit Calculator")
    st.caption("RD — Fixed monthly deposits with bank interest")
    col1, col2 = st.columns([1, 2])
    with col1:
        monthly = st.slider("Monthly Deposit (₹)", 100, 100000, 2000, 100)
        st.caption(fmt(monthly))
        rate  = st.slider("Annual Interest Rate (%)", 1.0, 10.0, 6.5, 0.1)
        years = st.slider("Duration (Years)", 1, 10, 3)
    invested, maturity, returns, ret_pct, data = calc_rd(monthly, rate, years)
    extra = f"💡 Depositing ₹{monthly:,}/month for {years} years gives **{fmt(maturity)}**"
    with col2:
        show_results(invested, maturity, returns, ret_pct, data, extra)


def page_ppf():
    st.title("📊 PPF Calculator")
    st.caption("Public Provident Fund — Government backed, tax-free (EEE status)")
    col1, col2 = st.columns([1, 2])
    with col1:
        yearly = st.slider("Yearly Investment (₹)", 500, 150000, 100000, 500)
        if yearly > 150000:
            st.warning("PPF limit is ₹1,50,000/year. Please reduce.")
        st.caption(fmt(yearly))
        rate  = st.slider("PPF Interest Rate (%)", 6.0, 9.0, 7.1, 0.1)
        years = st.slider("Duration (Years)", 15, 50, 15, 5)
        st.info(f"📌 80C benefit: ₹{min(yearly,150000):,}/year is tax deductible")
    invested, maturity, returns, ret_pct, data = calc_ppf(yearly, rate, years)
    extra = f"💡 PPF corpus after {years} years: **{fmt(maturity)}** — fully tax free on withdrawal"
    with col2:
        show_results(invested, maturity, returns, ret_pct, data, extra)


def page_insurance():
    st.title("🛡 Life Insurance / ULIP Calculator")
    st.caption("ULIP — Life cover + market-linked investment returns")
    col1, col2 = st.columns([1, 2])
    with col1:
        premium = st.slider("Annual Premium (₹)", 5000, 500000, 50000, 1000)
        st.caption(fmt(premium))
        years       = st.slider("Policy Term (Years)", 5, 40, 20)
        fund_return = st.slider("Expected Fund Return (%)", 4.0, 15.0, 10.0, 0.5)
        expense     = st.slider("Expense Charge (%)", 0.5, 3.0, 1.35, 0.05)
        age         = st.slider("Your Age", 18, 60, 30)
        sum_mult    = st.selectbox("Sum Assured", ["10x Annual Premium", "7x Annual Premium"])
        mult        = 10 if "10x" in sum_mult else 7
    invested, maturity, returns, ret_pct, sum_assured, data = calc_insurance(
        premium, years, fund_return, expense, age)
    extra = (f"🛡 Life Cover (Sum Assured): **{fmt(sum_assured)}**  |  "
             f"💡 If same premium in MF at {fund_return}%: "
             f"**{fmt(calc_sip(premium/12, fund_return, years)[1])}**")
    with col2:
        show_results(invested, maturity, returns, ret_pct, data, extra)


def page_mf():
    st.title("📈 Mutual Fund Calculator")
    st.caption("Equity Mutual Fund — SIP + Lumpsum with LTCG tax option")
    col1, col2 = st.columns([1, 2])
    with col1:
        lumpsum = st.slider("One-time Lumpsum (₹)", 0, 10000000, 0, 10000)
        st.caption(fmt(lumpsum))
        monthly = st.slider("Monthly SIP (₹)", 0, 100000, 5000, 500)
        st.caption(fmt(monthly))
        cagr       = st.slider("Expected CAGR (%)", 1.0, 30.0, 14.0, 0.5)
        years      = st.slider("Duration (Years)", 1, 40, 10)
        apply_ltcg = st.checkbox("Apply 10% LTCG Tax (above ₹1L gains)")
        inflation  = st.checkbox("Adjust for Inflation (6%)")
    invested, maturity, returns, ret_pct, tax, post_tax, data = calc_mf(
        lumpsum, monthly, cagr, years, apply_ltcg)
    if apply_ltcg:
        extra = f"📌 LTCG Tax Payable: **{fmt(tax)}**  |  Post-tax Value: **{fmt(post_tax)}**"
    elif inflation:
        real  = maturity / (1.06 ** years)
        extra = f"💡 Real value in today's money: **{fmt(real)}**"
    else:
        extra = f"💡 Total corpus: **{fmt(maturity)}** | Absolute Return: {ret_pct:.1f}%"
    with col2:
        show_results(invested, maturity, returns, ret_pct, data, extra)


def page_compare():
    st.title("⚖ Compare All Investments")
    st.caption("Run all calculators with same inputs and compare maturity values")
    col1, col2 = st.columns([1, 3])
    with col1:
        amount = st.slider("Monthly / Yearly Amount (₹)", 500, 100000, 5000, 500)
        years  = st.slider("Duration (Years)", 1, 40, 10)
        rate   = st.slider("Expected Return / Rate (%)", 1.0, 20.0, 12.0, 0.5)
        go_btn = st.button("🚀 Compare All", type="primary", use_container_width=True)

    if go_btn or True:
        _, sip_mat,  _, _, _         = calc_sip(amount, rate, years)
        _, fd_mat,   _, _, _         = calc_fd(amount * 12, rate if rate <= 15 else 15, min(years, 10))
        _, rd_mat,   _, _, _         = calc_rd(amount, min(rate, 10), min(years, 10))
        _, ppf_mat,  _, _, _         = calc_ppf(amount * 12, min(rate, 9), max(years, 15))
        _, ins_mat,  _, _, _, _      = calc_insurance(amount * 12, years, rate, 1.35, 30)
        _, mf_mat,   _, _, _, _, _   = calc_mf(0, amount, rate, years)

        names  = ["SIP", "Fixed Deposit", "Recurring Deposit", "PPF", "Insurance/ULIP", "Mutual Fund"]
        values = [sip_mat, fd_mat, rd_mat, ppf_mat, ins_mat, mf_mat]
        risks  = ["Medium", "Low", "Low", "Low", "Low-Medium", "High"]

        with col2:
            st.plotly_chart(compare_chart(names, values), use_container_width=True)

            df = pd.DataFrame({
                "Investment":    names,
                "Invested":      [fmt(amount * 12 * years)] * 6,
                "Maturity Value":[fmt(v) for v in values],
                "Risk":          risks
            })
            st.dataframe(df, use_container_width=True, hide_index=True)

            best = names[values.index(max(values))]
            st.success(f"🏆 Best Return: **{best}** — {fmt(max(values))}")
            st.warning("⚠ Higher return = higher risk. Diversification is recommended.")


# ─── SIDEBAR & ROUTING ────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📈 Investment Calculator")
    st.caption("Smart financial planning tool")
    st.divider()
    page = st.radio("Select Calculator", [
        "🏦 SIP",
        "🏛 Fixed Deposit",
        "🔄 Recurring Deposit",
        "📊 PPF",
        "🛡 Life Insurance / ULIP",
        "📈 Mutual Fund",
        "⚖ Compare All"
    ])
    st.divider()
    st.caption("⚠ For educational purposes only. Not financial advice.")

if   "SIP"        in page: page_sip()
elif "Fixed"      in page: page_fd()
elif "Recurring"  in page: page_rd()
elif "PPF"        in page: page_ppf()
elif "Insurance"  in page: page_insurance()
elif "Mutual"     in page: page_mf()
elif "Compare"    in page: page_compare()
