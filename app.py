import streamlit as st
import sqlite3
import pandas as pd
from agent import run_order_agent

st.set_page_config(
    page_title="Wholesale Order Copilot",
    page_icon="📦",
    layout="wide",
)


def normalize_agent_text(raw_output) -> str:
    """Converts LangChain content blocks or strings into clean readable text."""
    if raw_output is None:
        return ""
    if isinstance(raw_output, str):
        return raw_output.strip()
    if isinstance(raw_output, list):
        parts = []
        for item in raw_output:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
        return "\n".join(p.strip() for p in parts if p and p.strip()).strip()
    if isinstance(raw_output, dict) and "text" in raw_output:
        return str(raw_output["text"]).strip()
    return str(raw_output).strip()


@st.cache_data
def load_sample_inventory(db_path: str = "wholesale.db") -> pd.DataFrame:
    conn = sqlite3.connect(db_path)
    df = pd.read_sql_query(
        "SELECT product_id, product_name, product_price, stock_qty FROM inventory LIMIT 10",
        conn,
    )
    conn.close()
    return df


st.title("📦 Wholesale Order & Anomaly Copilot")
st.caption("Messy buyer message → Structured extraction → Deterministic stock/price/spike check → Ready reply")

# Sidebar with sample SKUs
with st.sidebar:
    st.header("Sample Inventory SKUs")
    try:
        inv_preview = load_sample_inventory()
        st.dataframe(inv_preview, use_container_width=True, hide_index=True)
    except Exception as e:
        st.warning(f"Could not load inventory preview: {e}")

# Preset test messages
if "order_input" not in st.session_state:
    st.session_state.order_input = "Hey, please send 2 units of product 1360."

col_p1, col_p2, col_p3 = st.columns(3)
with col_p1:
    if st.button("✅ Normal Order Test", use_container_width=True):
        st.session_state.order_input = "Hey, please send 2 units of product 1360."
with col_p2:
    if st.button("🚨 Spike + Price Test", use_container_width=True):
        st.session_state.order_input = "Urgent need 500 of 1360 at $1 each"
with col_p3:
    if st.button("❓ Missing Details Test", use_container_width=True):
        st.session_state.order_input = "Need some smart watch urgently"

order_text = st.text_area(
    "Paste messy customer order message",
    key="order_input",
    height=110,
)

if st.button("Analyze Order", type="primary"):
    if not order_text.strip():
        st.error("Please enter a customer order message first.")
    else:
        with st.spinner("Extracting order fields & checking anomalies..."):
            result = run_order_agent(order_text.strip())

        extracted = result.get("extracted", {})
        check = result.get("check_result", {})
        status = check.get("status", "FLAGGED")

        st.divider()

        # Status Banner
        if status == "APPROVED":
            st.success("STATUS: APPROVED — Ready for sales order & stock reservation")
        else:
            st.error("STATUS: FLAGGED — Needs ops review or buyer clarification")

        # Extracted Fields Row
        st.subheader("Extracted Order Fields")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Product ID", extracted.get("product_id") if extracted.get("product_id") is not None else "—")
        m2.metric("Requested Qty", extracted.get("requested_qty") if extracted.get("requested_qty") is not None else "—")
        m3.metric("Quoted Price", f"${extracted['quoted_price']}" if extracted.get("quoted_price") is not None else "—")
        m4.metric("Customer ID", extracted.get("customer_id") if extracted.get("customer_id") is not None else "—")

        # Anomalies & Catalog Info
        left_col, right_col = st.columns(2)
        with left_col:
            st.subheader("Deterministic Check Details")
            anomalies = check.get("anomalies", [])
            if anomalies:
                for a in anomalies:
                    st.write(f"• {a}")
            else:
                st.write("No anomalies detected.")
            if check.get("recommended_action"):
                st.info(f"**Recommended Action:** {check['recommended_action']}")

        with right_col:
            st.subheader("Agent Summary & Reply Draft")
            clean_reply = normalize_agent_text(result.get("agent_response") or result.get("response_draft"))
            st.markdown(clean_reply)