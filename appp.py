import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np
import altair as alt

st.write("""
# Fake Investment Product Quick Quote Generator
This is a FAKE Product, merely used to test code infrastructure
""")

st.write("""
This FAKE product, takes in a fixed amount of money at the start of every month and invests it in your portfolio to help grow your wealth.
Customers have the option to choose among various investment strategies depending on their own risk apetite and expected returns.
""")

################ Parameters ################

params = [
   {"name": "Gold",
    "rate": 0.05,
    "variance": 0.01},
   {"name": "Pokemon Cards",
    "rate": 0.08,
    "variance": 0.04},
   {"name": "Limited Edition Shoes",
    "rate": 0.03,
    "variance": 0.03},
   {"name": "Play Poker with Biss",
    "rate": 0.14,
    "variance": 0.24}
]

################ Customer Investment Decision ################
inv = st.radio("Investment Strategy", [x["name"] for x in params])

luck = "Average"
if inv == "Play Poker with Biss":
    st.write("As with all card games, this strategy involves high variance in returns. Please rate your luck level recently")
    luck = st.select_slider("Rate your luck", ["Very Unlucky", "Unlucky", "Average", "Lucky", "Very Lucky"])


info_dump = {
    "Strategy": ["Gold", "Pokemon Cards", "Limited Edition Shoes", "Play Poker with Biss"],
    "Projected Annualised Return": ["**5%**", "**8%**", "**3%**", "**14%**"],
    "Notes": ["Relatively stable investment option", 
              "Unconventional choice, but has historically shown results",
              "Very unconcentional choice, can be hit or miss",
              "Very high potential returns, but has :orange[**high volatility**] "],
}
#:green[Done]

with st.expander("View investment Strategy Details"):
    st.table(info_dump, border="horizontal")

prem = st.number_input("Monthly Premium", 0, 4000, step = 100)
term = st.slider("Premium Term (Years)", 5, 15) * 12

running = st.button("Calculate")

#### Calculation Execute ####

if running:
    assets = ["Gold", "Pokemon Cards", "Shoes", "Poker"]
    investment_names = [
        "Gold",
        "Pokemon Cards",
        "Limited Edition Shoes",
        "Play Poker with Biss",
    ]
    colors = ["#D7B700", "#FF0000", "#1502EC", "#1A8D00"]
    selected_idx = investment_names.index(inv)

    # Rates and variances are annual and stored as decimals.
    annual_rates = np.array([item["rate"] for item in params], dtype=float)
    annual_variances = np.array(
        [item["variance"] for item in params], dtype=float
    )

    luck_multipliers = {
        "Very Unlucky": -0.5,
        "Unlucky": 0.5,
        "Average": 1.0,
        "Lucky": 1.2,
        "Very Lucky": 1.5,
    }
    annual_rates[3] *= luck_multipliers.get(luck, 1.0)
    annual_growth = 1 + annual_rates

    c1_rate = 0.008 if term <= 120 else 0.005
    if prem <= 500:
        c2_rate = 0.005
    elif prem <= 1000:
        c2_rate = 0.004
    else:
        c2_rate = 0.002

    months = np.arange(1, term + 61)
    contributions = np.where(months <= term, prem, 0.0)
    charges = contributions * (c1_rate + c2_rate)
    net_contributions = contributions - charges

    year_end_mask = months % 12 == 0
    years = months[year_end_mask] // 12

    # Flat projection: convert effective annual growth to monthly growth.
    monthly_growth = annual_growth ** (1 / 12)
    flat_balances = np.empty((len(months), len(assets)))
    balance = np.zeros(len(assets))

    for i, net_premium in enumerate(net_contributions):
        balance = (balance + net_premium) * monthly_growth
        flat_balances[i] = balance

    proj = pd.DataFrame(flat_balances, columns=assets)
    proj.insert(0, "Month", months)
    proj.insert(1, "Monthly Contribution", contributions)
    proj.insert(2, "Charges", charges)

    proj_annual = proj.loc[year_end_mask].drop(columns="Month").reset_index(drop=True)
    proj_annual.insert(0, "Year", years)

    selected_column = assets[selected_idx]
    final_value = proj_annual[selected_column].iloc[-1]
    last_year = proj_annual["Year"].iloc[-1]

    proj_annual = proj_annual.round(2).style.format("{:,.0f}")

    st.dataframe(proj_annual, use_container_width=True, hide_index=True)
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Total Invested", f"${prem * term:,.0f}")
    with col2:
        st.metric(f"Projected Returns After {last_year} years", f"${final_value:,.0f}")
    
    dynamic_colors = [
        f"{color}{'FF' if i == selected_idx else '56'}"
        for i, color in enumerate(colors)
    ]

    tab1, tab2 = st.tabs(["Flat Projection", "Projection with Volatility"])

    with tab1:
        st.subheader(f"{investment_names[selected_idx]} projection")
        st.line_chart(
            proj_annual,
            x="Year",
            y=assets,
            y_label="Projected Value",
            color=dynamic_colors,
        )

    with tab2:
        st.subheader(f"{investment_names[selected_idx]} w/ volatility projection")

        mean_growth = annual_growth[selected_idx]
        return_variance = annual_variances[selected_idx]

        if mean_growth <= 0 or return_variance < 0:
            st.error(
                "Enter an annual return above −100% "
                "and a nonnegative annual variance."
            )
        else:
            # Calibrate annual growth to the input mean and variance.
            log_variance = np.log1p(return_variance / mean_growth**2)
            log_mean = np.log(mean_growth) - log_variance / 2

            n_paths = 5_000
            n_sim_years = (len(months) + 11) // 12
            rng = np.random.default_rng(67)
            simulated_annual_growth = rng.lognormal(
                mean=log_mean,
                sigma=np.sqrt(log_variance),
                size=(n_sim_years, n_paths),
            )
            simulated_monthly_growth = simulated_annual_growth ** (1 / 12)

            balance = np.zeros(n_paths)
            year_end_balances = np.empty((len(years), n_paths))

            for i, net_premium in enumerate(net_contributions):
                year_idx = i // 12
                balance = (
                    (balance + net_premium)
                    * simulated_monthly_growth[year_idx]
                )
                if (i + 1) % 12 == 0:
                    year_end_balances[year_idx] = balance

            p10, median, p90 = np.percentile(
                year_end_balances, [10, 50, 90], axis=1
            )
            proj_annual_vol = pd.DataFrame({
                "Year": years,
                "P10": p10,
                "Median": median,
                "P90": p90,
            })

            color = colors[selected_idx]
            chart = alt.Chart(proj_annual_vol).encode(
                x=alt.X("Year:Q", axis=alt.Axis(format="d", tickMinStep=1)),
                tooltip=[
                    alt.Tooltip("Year:Q", format="d"),
                    alt.Tooltip("P10:Q", title="10th percentile", format="$,.0f"),
                    alt.Tooltip("Median:Q", format="$,.0f"),
                    alt.Tooltip("P90:Q", title="90th percentile", format="$,.0f"),
                ],
            )

            band = chart.mark_area(color=color, opacity=0.2).encode(
                y=alt.Y(
                    "P10:Q",
                    title="Projected Value",
                    axis=alt.Axis(format="$,.0f"),
                ),
                y2="P90:Q",
            )
            median_line = chart.mark_line(color=color, strokeWidth=2.5).encode(
                y=alt.Y("Median:Q", title="Projected Value"),
            )

            st.altair_chart(band + median_line, use_container_width=True)
            st.caption(
                "The line shows the median. The shaded area shows the "
                "10th–90th percentile range at each year-end across 5,000 paths."
            )



#expand = st.expander("My label", icon=":material/info:")
#expand.write("Inside the expander.")
#pop = st.popover("Button label")
#pop.checkbox("Show all")

# cd "c:\Users\user\Documents\Python Folder\New folder"
# py -m streamlit.web.cli run appp.py
