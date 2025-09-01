import streamlit as st
import pandas as pd
from pathlib import Path
import base64
import traceback
from typing import Dict, Any, List, Optional

# --- AANGEPASTE IMPORT: Haalt nu ook de usage logs functie op ---
try:
    from utils.manager_utils import get_all_users, reset_user_password, get_api_usage_logs

    USER_MANAGER_AVAILABLE = True
except ImportError:
    USER_MANAGER_AVAILABLE = False


    # Definieer dummy functies als de import mislukt
    def get_all_users():
        return []


    def reset_user_password(uid, pwd):
        return False


    def get_api_usage_logs(limit=50):
        return []

# --- Pagina Config & Styling (blijft ongewijzigd) ---
st.set_page_config(page_title="Admin Panel | ScrubHub", page_icon="🛡️", layout="wide")
try:
    ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
except NameError:
    ASSETS_DIR = Path("assets")


def set_usermanager_page_styling(background_image_path: Path):
    # Styling code blijft hetzelfde
    pass


set_usermanager_page_styling(ASSETS_DIR / "background_blue.jpg")

# --- Authenticatie Check (blijft ongewijzigd) ---
if 'user_info' not in st.session_state or not st.session_state.user_info or not st.session_state.user_info.get(
        'is_admin'):
    st.warning("You must be logged in as an administrator to view this page.")
    if st.button("Go to Login Page"):
        st.switch_page("a_Login.py")
    st.stop()


# ==================================
# USER MANAGEMENT DASHBOARD LAYOUT
# ==================================
def user_management_dashboard_layout():
    st.markdown(f"<h1 style='text-align: center; color: white;'>User Management Dashboard</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center; color: #E0E0E0;'>View users and monitor AI API costs.</p>",
                unsafe_allow_html=True)
    st.markdown("<hr style='border-top: 1px solid #B71C1C; margin-bottom: 1.5em;'>", unsafe_allow_html=True)

    if not USER_MANAGER_AVAILABLE:
        st.error("User management functions are unavailable.")
        return

    # --- AI Cost Tracker Section ---
    st.subheader("AI Cost & Usage Tracker")
    try:
        # get_api_usage_logs() should fetch a DataFrame with the correct column names
        logs_df = get_api_usage_logs()

        if logs_df.empty:
            st.info("No AI usage has been logged yet.")
        else:
            # --- THIS IS THE FIX ---
            # We now use the correct 'cost_usd' column that exists in your database.
            total_cost = logs_df['cost_usd'].sum()
            # --- END OF FIX ---

            total_requests = len(logs_df)
            avg_cost_per_req = total_cost / total_requests if total_requests > 0 else 0

            col1, col2, col3 = st.columns(3)
            col1.metric("Total Estimated Cost (USD)", f"${total_cost:,.4f}")
            col2.metric("Total AI Requests Logged", f"{total_requests}")
            col3.metric("Avg. Cost / Request", f"${avg_cost_per_req:,.4f}")

            with st.expander("View Recent AI Requests Log"):
                # Ensure the column names here match what get_api_usage_logs() returns
                # The backend function should return 'email', 'model_used', 'prompt_tokens',
                # 'completion_tokens', 'cost_usd', and 'timestamp'.

                # Check if 'total_tokens' column exists, if not, create it
                if 'total_tokens' not in logs_df.columns:
                    logs_df['total_tokens'] = logs_df['prompt_tokens'] + logs_df['completion_tokens']

                display_df = logs_df.rename(columns={
                    'email': 'User Email',
                    'model_used': 'Model',
                    'prompt_tokens': 'Input Tokens',
                    'completion_tokens': 'Output Tokens',
                    'total_tokens': 'Total Tokens',
                    'cost_usd': 'Cost (USD)',  # <-- CORRECTED COLUMN NAME
                    'timestamp': 'Timestamp'
                })

                # Format the cost column for display
                display_df['Cost (USD)'] = display_df['Cost (USD)'].apply(lambda x: f"{x:.6f}")

                # Define the order of columns for a clean display
                column_order = ['Timestamp', 'User Email', 'Model', 'Input Tokens', 'Output Tokens', 'Total Tokens',
                                'Cost (USD)']

                st.dataframe(display_df[column_order], use_container_width=True, hide_index=True)

    except Exception as e:
        st.error(f"Failed to load AI usage data: {e}")
        print(traceback.format_exc())

    st.markdown("<hr style='border-top: 1px solid #B71C1C; margin-top:1.5em; margin-bottom:1em;'>",
                unsafe_allow_html=True)

    # --- Registered Users List Section (in English) ---
    st.subheader("Registered Users List")
    try:
        users_list_data = get_all_users()
        if not users_list_data:
            st.info("No users found in the database.")
        else:
            df_users = pd.DataFrame(users_list_data)

            if 'created_at' in df_users.columns:
                df_users['Registration Date'] = pd.to_datetime(df_users['created_at'], errors='coerce').dt.strftime(
                    '%Y-%m-%d %H:%M')
            else:
                df_users['Registration Date'] = "N/A"

            df_users.rename(columns={
                'id': 'User ID', 'email': 'Email Address',
                'is_admin': 'Admin Status'
            }, inplace=True)

            display_cols = ['User ID', 'Email Address', 'Admin Status', 'Registration Date']
            st.dataframe(df_users[display_cols], use_container_width=True, hide_index=True)
            st.caption(f"Total registered users: {len(df_users)}")

    except Exception as e:
        st.error(f"Failed to fetch user data: {e}")

    # <-- DEEL 2 (tweede *********): Voeg de sectie voor 'User Actions' toe -->
    st.subheader("🛠️ User Actions")

    # Zorg ervoor dat de gebruikerslijst (users_list_data) bestaat en niet leeg is
    if 'users_list_data' in locals() and users_list_data:
        # Maak een lijst van e-mailadressen voor de dropdown, met een lege optie bovenaan
        user_email_options = [""] + sorted([user['email'] for user in users_list_data])

        selected_email_for_action = st.selectbox(
            "Select User by Email to Manage Actions:",
            options=user_email_options,
            format_func=lambda x: "Select a user..." if x == "" else x,
            key="admin_select_user_for_actions"
        )

        # Als een gebruiker is geselecteerd in de dropdown
        if selected_email_for_action:
            # Vind de volledige data van de geselecteerde gebruiker
            selected_user_data = next((user for user in users_list_data if user['email'] == selected_email_for_action),
                                      None)

            if selected_user_data:
                user_id_to_manage = selected_user_data['id']
                st.markdown(f"Managing User: **{selected_user_data['email']}** (ID: {user_id_to_manage})")

                # Expander voor het resetten van het wachtwoord
                with st.expander("🔑 Reset User Password"):
                    with st.form(key=f"admin_reset_password_form_{user_id_to_manage}"):
                        new_password = st.text_input("Enter New Password:", type="password",
                                                     key=f"admin_new_pass_{user_id_to_manage}")
                        confirm_new_password = st.text_input("Confirm New Password:", type="password",
                                                             key=f"admin_confirm_pass_{user_id_to_manage}")
                        submit_reset_btn = st.form_submit_button("Reset This User's Password")

                        if submit_reset_btn:
                            if not new_password or not confirm_new_password:
                                st.warning("Please enter and confirm the new password.", icon="⚠️")
                            elif new_password != confirm_new_password:
                                st.error("Passwords do not match!", icon="❌")
                            elif len(new_password) < 8:
                                st.error("For security, password must be at least 8 characters long.", icon="❌")
                            else:
                                success = reset_user_password(user_id_to_manage, new_password)
                                if success:
                                    st.success(f"Password for {selected_email_for_action} has been reset successfully!")
                                else:
                                    st.error("Password reset failed. Please check logs or try again.")
    else:
        st.info("No users available to perform actions on.")

# --- SCRIPT EXECUTION ---
if __name__ == "__main__":
    user_management_dashboard_layout()