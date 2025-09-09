import streamlit as st
import pandas as pd

st.set_page_config(page_title="Fair Splitter — Split Dinner/Trip Bills", page_icon="💸")
st.title("Fair Splitter")
st.write("Enter the total amount and number of people. Optionally add each person's name and contribution; the app will compute how much each should pay or get back and a minimal settlement plan.")

# -------------------------
# Inputs
# -------------------------
total_amount = st.number_input(
    "Total amount (currency units)",
    min_value=0.0,
    value=0.0,
    step=0.01,
    format="%.2f",
    help="Total bill amount (e.g. 123.45)."
)

num_people = st.number_input(
    "Number of people",
    min_value=1,
    value=2,
    step=1,
    format="%d",
    help="How many people are sharing the bill?"
)
num_people = int(num_people)  # ensure integer

st.markdown("---")
use_details = st.checkbox("Enter each person's name and contribution (optional)", value=False)

names = []
contribs = []
if use_details:
    st.subheader("Names & contributions")
    st.write("Fill each person's name and what they already paid (contribution). Leave contribution 0 if they haven't paid yet.")
    for i in range(num_people):
        col_name, col_contrib = st.columns([2, 1])
        default_name = f"Person {i+1}"
        name = col_name.text_input(f"Name #{i+1}", key=f"name_{i}", value=default_name)
        contrib = col_contrib.number_input(
            f"Contribution #{i+1}",
            min_value=0.0,
            step=0.01,
            key=f"contrib_{i}",
            format="%.2f"
        )
        names.append(name.strip() if name.strip() else default_name)
        contribs.append(float(contrib))
else:
    # default names and zero contributions
    names = [f"Person {i+1}" for i in range(num_people)]
    contribs = [0.0 for _ in range(num_people)]

st.markdown("---")

# -------------------------
# Calculations (use cents to avoid tiny rounding issues)
# -------------------------
def to_cents(x):
    return int(round(float(x) * 100))

total_cents = to_cents(total_amount)
contribs_cents = [to_cents(c) for c in contribs]

# Distribute the total_amount cents evenly and distribute remainder cents to first people.
base_share = total_cents // num_people
remainder = total_cents % num_people
expected_cents_list = [base_share + (1 if i < remainder else 0) for i in range(num_people)]
expected_shares = [ec / 100.0 for ec in expected_cents_list]

# Balances (positive => person should get back; negative => person owes)
balances_cents = [contribs_cents[i] - expected_cents_list[i] for i in range(num_people)]
balances = [bc / 100.0 for bc in balances_cents]

# Build dataframe for display
df = pd.DataFrame({
    "Name": names,
    "Contribution": [c / 100.0 for c in contribs_cents],
    "Expected share": expected_shares,
    "Balance (positive = gets back)": balances
})

# Round displayed numeric columns to 2 decimals
df["Contribution"] = df["Contribution"].map(lambda x: f"{x:.2f}")
df["Expected share"] = df["Expected share"].map(lambda x: f"{x:.2f}")
df["Balance (positive = gets back)"] = df["Balance (positive = gets back)"].map(lambda x: f"{x:.2f}")

st.subheader("Per-person breakdown")
st.table(df)

# Totals & warnings
total_contribs_cents = sum(contribs_cents)
st.write("---")
col1, col2, col3 = st.columns(3)
col1.metric("Total bill", f"{total_cents/100:.2f}")
col2.metric("Total contributions", f"{total_contribs_cents/100:.2f}")
col3.metric("Net (contrib - bill)", f"{(total_contribs_cents - total_cents)/100:.2f}")

if total_contribs_cents != total_cents:
    st.warning(
        "Sum of contributions differs from total bill. "
        "Balances are computed relative to the total bill you entered. "
        f"Net difference = {(total_contribs_cents - total_cents)/100:.2f}."
    )
else:
    st.success("Contributions match the total bill. Balances sum to zero.")

# -------------------------
# Minimal settlement plan (greedy pairing creditors and debtors)
# -------------------------
def compute_settlement(names, balances_cents):
    creditors = []
    debtors = []
    for i, bal in enumerate(balances_cents):
        if bal > 0:
            creditors.append([i, bal])  # will receive money
        elif bal < 0:
            debtors.append([i, -bal])   # owes money (store positive owed amount)

    # sort just to keep deterministic order (not strictly necessary)
    creditors.sort(key=lambda x: x[0])
    debtors.sort(key=lambda x: x[0])

    i, j = 0, 0
    payments = []  # tuples: (from_name, to_name, cents)
    while i < len(debtors) and j < len(creditors):
        debtor_idx, owe = debtors[i]
        creditor_idx, recv = creditors[j]
        pay = min(owe, recv)
        payments.append((names[debtor_idx], names[creditor_idx], pay))
        debtors[i][1] -= pay
        creditors[j][1] -= pay
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return payments

settlements = compute_settlement(names, balances_cents)

if len(settlements) == 0:
    st.info("No settlement needed (everyone already paid exactly their share).")
else:
    st.subheader("Settlement plan (who pays whom)")
    settle_df = pd.DataFrame([
        {"From": frm, "To": to, "Amount": f"{c/100.0:.2f}"}
        for frm, to, c in settlements
    ])
    st.table(settle_df)

st.markdown("---")
st.info("Tip: If you want to change who paid what, toggle 'Enter each person's name and contribution' and update values. The settlement plan updates automatically.")
