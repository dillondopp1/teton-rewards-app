import streamlit as st
import sqlalchemy
from sqlalchemy.orm import Session
from datetime import datetime, date, timedelta
from db import (
    SessionLocal, Member, ActivityLedger, Promotion, Campaign, Announcement, SendLog,
    Reward, Redemption,
    ActivityType, SendMode, CampaignStatus, Audience, SendKind
)
import os
from PIL import Image
import io
import csv
import pandas as pd
from twilio.rest import Client
import re

# Page config
st.set_page_config(
    page_title="Teton Running Loyalty",
    page_icon="🏃",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if "page" not in st.session_state:
    st.session_state.page = "Customer Lookup"
if "selected_member" not in st.session_state:
    st.session_state.selected_member = None
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if "sms_enabled" not in st.session_state:
    st.session_state.sms_enabled = True  # Default to enabled

# Twilio Configuration - Read from environment variables or Streamlit secrets
# For local development, set environment variables or use .streamlit/secrets.toml
# For Streamlit Cloud, set secrets in the dashboard
try:
    # Try to get from Streamlit secrets first (for Streamlit Cloud)
    if hasattr(st, 'secrets') and 'TWILIO' in st.secrets:
        TWILIO_ACCOUNT_SID = st.secrets.TWILIO.TWILIO_ACCOUNT_SID
        TWILIO_AUTH_TOKEN = st.secrets.TWILIO.TWILIO_AUTH_TOKEN
        TWILIO_PHONE_NUMBER = st.secrets.TWILIO.TWILIO_PHONE_NUMBER
    else:
        # Fallback to environment variables (no hardcoded defaults for security)
        TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
        TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
        TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
except:
    # Fallback for local development
    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")

# Initialize Twilio client
twilio_client = None
try:
    if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN:
        twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
except Exception as e:
    # Will show warning in sidebar if not configured
    pass

def normalize_phone(phone):
    """Normalize phone number to E.164 format for Twilio."""
    if not phone:
        return None
    # Remove all non-digit characters except +
    phone = re.sub(r'[^\d+]', '', phone)
    # If it doesn't start with +, assume US number and add +1
    if not phone.startswith('+'):
        # Remove leading 1 if present
        if phone.startswith('1') and len(phone) == 11:
            phone = phone[1:]
        # Add +1 for US numbers
        if len(phone) == 10:
            phone = '+1' + phone
    return phone

def send_sms_via_twilio(to_phone, message):
    """Send SMS via Twilio API."""
    if not twilio_client:
        return False, "Twilio client not initialized"
    
    try:
        normalized_phone = normalize_phone(to_phone)
        if not normalized_phone:
            return False, "Invalid phone number"
        
        # Add opt-out message as required by Twilio
        if "Reply STOP to opt out" not in message:
            message = message + "\n\nReply STOP to opt out."
        
        message_obj = twilio_client.messages.create(
            body=message,
            from_=TWILIO_PHONE_NUMBER,
            to=normalized_phone
        )
        return True, message_obj.sid
    except Exception as e:
        return False, str(e)

# Create uploads directory
os.makedirs("uploads", exist_ok=True)

# Helper functions
def get_db_session():
    return SessionLocal()

def add_points_to_member(db: Session, member_id: int, dollars_spent: float, note: str = None):
    """Add points for a purchase and update ledger."""
    points = int(dollars_spent)  # Floor to int
    member = db.query(Member).filter(Member.id == member_id).first()
    if member:
        member.points_balance += points
        ledger_entry = ActivityLedger(
            member_id=member_id,
            type=ActivityType.EARN.value,
            dollars_spent=dollars_spent,
            points_change=points,
            note=note or f"Purchase: ${dollars_spent:.2f}"
        )
        db.add(ledger_entry)
        db.commit()
        return True
    return False

def assign_points_manually(db: Session, member_id: int, points: int, note: str = None):
    """Manually assign points (not tied to a dollar amount)."""
    member = db.query(Member).filter(Member.id == member_id).first()
    if member:
        member.points_balance += points
        ledger_entry = ActivityLedger(
            member_id=member_id,
            type=ActivityType.EARN.value,
            points_change=points,
            note=note or f"Manual assignment: {points} points"
        )
        db.add(ledger_entry)
        db.commit()
        return True
    return False

def redeem_points(db: Session, member_id: int, points: int, note: str = None):
    """Redeem points and update ledger."""
    member = db.query(Member).filter(Member.id == member_id).first()
    if member and member.points_balance >= points:
        member.points_balance -= points
        ledger_entry = ActivityLedger(
            member_id=member_id,
            type=ActivityType.REDEEM.value,
            points_change=-points,
            note=note or f"Redeemed {points} points"
        )
        db.add(ledger_entry)
        db.commit()
        return True
    return False

def redeem_reward(db: Session, member_id: int, reward_id: int):
    """Redeem a reward - subtracts points and creates redemption record."""
    member = db.query(Member).filter(Member.id == member_id).first()
    reward = db.query(Reward).filter(Reward.id == reward_id, Reward.active == True).first()
    
    if not member:
        return False, "Member not found"
    if not reward:
        return False, "Reward not found or inactive"
    if member.points_balance < reward.points_required:
        return False, f"Insufficient points. Need {reward.points_required}, have {member.points_balance}"
    
    # Deduct points
    member.points_balance -= reward.points_required
    
    # Create ledger entry
    ledger_entry = ActivityLedger(
        member_id=member_id,
        type=ActivityType.REDEEM.value,
        points_change=-reward.points_required,
        note=f"Redeemed: {reward.name}"
    )
    db.add(ledger_entry)
    
    # Create redemption record
    redemption = Redemption(
        member_id=member_id,
        reward_id=reward_id,
        points_spent=reward.points_required
    )
    db.add(redemption)
    
    db.commit()
    return True, f"Successfully redeemed {reward.name}!"

# Sidebar Navigation
st.sidebar.title("🏃 Teton Running")

# Login/Logout button in sidebar
if not st.session_state.authenticated:
    st.sidebar.divider()
    with st.sidebar:
        password_input = st.text_input("Password", type="password", key="sidebar_password")
        if st.button("🔐 Login", use_container_width=True):
            if password_input == "1234":
                st.session_state.authenticated = True
                st.success("Login successful!")
                st.rerun()
            else:
                st.error("Incorrect password")
else:
    st.sidebar.divider()
    
    # SMS Settings
    st.sidebar.subheader("SMS Settings")
    sms_enabled = st.sidebar.checkbox("Enable SMS Sending", value=st.session_state.sms_enabled, key="sms_toggle")
    st.session_state.sms_enabled = sms_enabled
    if twilio_client:
        st.sidebar.success("✅ Twilio connected")
    else:
        st.sidebar.error("❌ Twilio not configured")
    
    st.sidebar.divider()
    if st.sidebar.button("🚪 Logout", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.page = "Customer Lookup"
        st.rerun()

# Navigation items - Customer Lookup always visible, others only if authenticated
nav_items = {
    "Customer Lookup": {"icon": "🏪", "always_visible": True},
    "Campaigns": {
        "icon": "📢",
        "subitems": ["Promotions", "AutoPilot", "Campaign Reach"],
        "always_visible": False
    },
    "Announcements": {"icon": "📣", "always_visible": False},
    "Rewards": {"icon": "🎁", "always_visible": False},
    "Members": {"icon": "👥", "always_visible": False},
    "Activity": {"icon": "📊", "always_visible": False},
    "Settings": {
        "icon": "⚙️",
        "subitems": ["Business Profile", "Member Tiers", "Text-to-Join Codes", "Unusual Activity"],
        "always_visible": False
    }
}

# Filter navigation items based on authentication
visible_nav_items = {}
for key, value in nav_items.items():
    if value.get("always_visible", False) or st.session_state.authenticated:
        visible_nav_items[key] = value

if visible_nav_items:
    selected_section = st.sidebar.radio(
        "Navigation",
        list(visible_nav_items.keys()),
        format_func=lambda x: f"{visible_nav_items[x]['icon']} {x}"
    )
else:
    selected_section = "Customer Lookup"

if selected_section == "Customer Lookup":
    st.session_state.page = "Customer Lookup"
elif selected_section == "Announcements":
    st.session_state.page = "Announcements"
elif selected_section == "Rewards":
    st.session_state.page = "Rewards"
elif selected_section == "Campaigns":
    subitem = st.sidebar.radio(
        "Campaigns",
        visible_nav_items["Campaigns"]["subitems"],
        key="campaigns_subnav"
    )
    st.session_state.page = f"Campaigns - {subitem}"
elif selected_section == "Settings":
    subitem = st.sidebar.radio(
        "Settings",
        visible_nav_items["Settings"]["subitems"],
        key="settings_subnav"
    )
    st.session_state.page = f"Settings - {subitem}"
else:
    st.session_state.page = selected_section

# Main Content
page = st.session_state.page

# Password Protection (skip for Customer Lookup)
if page != "Customer Lookup":
    if not st.session_state.authenticated:
        # Redirect to Customer Lookup if not authenticated
        st.session_state.page = "Customer Lookup"
        st.rerun()

# Customer Lookup Page
if page == "Customer Lookup":
    st.title("Customer Lookup")
    
    db = get_db_session()
    
    # Center everything in a 50% width column
    col_left, col_center, col_right = st.columns([1, 2, 1])
    
    with col_center:
        # Phone number input
        phone_input = st.text_input("Enter Phone Number", key="portal_phone", placeholder="e.g., 2088211393 or (208) 821-1393")
        
        member = None
        if phone_input and phone_input.strip():
            # Normalize phone for search
            search_normalized = phone_input.replace("(", "").replace(")", "").replace("-", "").replace(" ", "").replace(".", "").strip()
            
            # Find member by phone
            all_members = db.query(Member).filter(Member.phone.isnot(None)).all()
            for m in all_members:
                phone_normalized = m.phone.replace("(", "").replace(")", "").replace("-", "").replace(" ", "").replace(".", "").strip()
                if search_normalized in phone_normalized or phone_input.strip() in m.phone:
                    member = m
                    break
        
        if member:
            st.divider()
            
            # Display customer info
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**Customer Name:** {member.name}")
                st.write(f"**Phone Number:** {member.phone}")
            with col2:
                st.metric("Current Points Balance", member.points_balance)
            
            st.divider()
            
            # Available Rewards
            st.subheader("Available Rewards")
            available_rewards = db.query(Reward).filter(
                Reward.active == True,
                Reward.points_required <= member.points_balance
            ).order_by(Reward.points_required.asc()).all()
            
            if available_rewards:
                for reward in available_rewards:
                    with st.container():
                        cols = st.columns([3, 1, 1])
                        cols[0].write(f"**{reward.name}** - {reward.points_required} points")
                        if reward.description:
                            cols[0].caption(reward.description)
                        if st.button("Redeem", key=f"redeem_{reward.id}_{member.id}", use_container_width=False):
                            success, message = redeem_reward(db, member.id, reward.id)
                            if success:
                                st.success(message)
                                db.refresh(member)
                                st.rerun()
                            else:
                                st.error(message)
                        st.divider()
            else:
                st.info("No rewards available. Customer needs more points or no rewards are configured.")
            
            # Assign points form
            st.subheader("Assign Points")
            with st.form("assign_points_form"):
                points_to_add = st.number_input("Points to Add", min_value=1, step=1, value=100, key="portal_points")
                note = st.text_input("Note (optional)", key="portal_note", placeholder="e.g., Purchase, Bonus, Adjustment")
                
                if st.form_submit_button("Assign Points", use_container_width=True):
                    if assign_points_manually(db, member.id, points_to_add, note or f"Manual assignment: {points_to_add} points"):
                        st.success(f"Successfully added {points_to_add} points to {member.name}!")
                        # Refresh member data
                        db.refresh(member)
                        st.rerun()
                    else:
                        st.error("Failed to add points")
            
            # Recent activity
            st.divider()
            st.subheader("Recent Activity")
            activities = db.query(ActivityLedger).filter(
                ActivityLedger.member_id == member.id
            ).order_by(ActivityLedger.ts.desc()).limit(10).all()
            
            if activities:
                for activity in activities:
                    st.write(f"**{activity.ts.strftime('%Y-%m-%d %H:%M')}** - {activity.type} - {activity.points_change:+d} pts")
                    if activity.note:
                        st.caption(activity.note)
                    st.divider()
            else:
                st.info("No activity yet")
        
        elif phone_input and phone_input.strip():
            st.warning("No customer found with that phone number")
            if st.button("Create New Customer"):
                st.session_state.create_customer_phone = phone_input
                st.session_state.page = "Members"
                st.rerun()
        
        else:
            st.info("Enter a phone number to look up a customer")
    
    db.close()

# Members Page
elif page == "Members":
    st.title("Members")
    
    db = get_db_session()
    
    # Stats
    total_members = db.query(Member).count()
    seven_days_ago = datetime.now() - timedelta(days=7)
    new_members = db.query(Member).filter(Member.created_at >= seven_days_ago).count()
    regular = db.query(Member).filter(Member.points_balance >= 100).count()
    vip = db.query(Member).filter(Member.points_balance >= 500).count()
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total members", total_members)
    col2.metric("New members", new_members)
    col3.metric("Regular", regular)
    col4.metric("VIP", vip)
    
    st.divider()
    
    # Import/Export Section
    col_import, col_export = st.columns(2)
    
    with col_import:
        st.subheader("📥 Import Members")
        uploaded_file = st.file_uploader("Upload CSV file", type=['csv'], key="import_csv", help="CSV should have columns: name, phone, email, channel_preference, opted_in, points_balance (optional)")
        if uploaded_file is not None:
            try:
                df = pd.read_csv(uploaded_file)
                st.write(f"**Found {len(df)} rows in CSV**")
                st.dataframe(df.head(), use_container_width=True)
                
                # Expected columns: name, phone, email, channel_preference, opted_in, points_balance
                required_cols = ['name']
                if all(col in df.columns for col in required_cols):
                    update_existing = st.checkbox("Update existing members' points if phone matches", value=False, key="update_existing_points")
                    if st.button("Import Members", key="import_btn", type="primary"):
                        imported = 0
                        skipped = 0
                        errors = []
                        
                        for idx, row in df.iterrows():
                            try:
                                name = str(row.get('name', '')).strip()
                                if not name:
                                    skipped += 1
                                    continue
                                
                                phone = str(row.get('phone', '')).strip() if pd.notna(row.get('phone')) else None
                                email = str(row.get('email', '')).strip() if pd.notna(row.get('email')) else None
                                channel = str(row.get('channel_preference', 'SMS')).strip() if pd.notna(row.get('channel_preference')) else 'SMS'
                                opted_in_val = row.get('opted_in', True)
                                if isinstance(opted_in_val, str):
                                    opted_in = opted_in_val.lower() in ['true', 'yes', '1', 'y']
                                else:
                                    opted_in = bool(opted_in_val) if pd.notna(opted_in_val) else True
                                
                                # Read points_balance from CSV if present
                                points_balance = 0
                                if 'points_balance' in df.columns and pd.notna(row.get('points_balance')):
                                    try:
                                        points_balance = int(float(str(row.get('points_balance', 0))))
                                    except (ValueError, TypeError):
                                        points_balance = 0
                                
                                # Check if member already exists (by phone if provided)
                                existing = None
                                if phone:
                                    existing = db.query(Member).filter(Member.phone == phone).first()
                                
                                if not existing:
                                    member = Member(
                                        name=name,
                                        phone=phone or None,
                                        email=email or None,
                                        channel_preference=channel if channel in ['SMS', 'EMAIL', 'NONE'] else 'SMS',
                                        opted_in=opted_in,
                                        points_balance=points_balance
                                    )
                                    db.add(member)
                                    db.flush()  # Flush to get member.id
                                    
                                    # Create ledger entry for imported points if any
                                    if points_balance > 0:
                                        ledger_entry = ActivityLedger(
                                            member_id=member.id,
                                            type=ActivityType.ADJUST,
                                            points_change=points_balance,
                                            note=f"Points imported from CSV"
                                        )
                                        db.add(ledger_entry)
                                    
                                    imported += 1
                                else:
                                    # Update existing member if checkbox is checked
                                    if update_existing and points_balance > 0:
                                        old_balance = existing.points_balance
                                        points_difference = points_balance - old_balance
                                        if points_difference != 0:
                                            existing.points_balance = points_balance
                                            ledger_entry = ActivityLedger(
                                                member_id=existing.id,
                                                type=ActivityType.ADJUST,
                                                points_change=points_difference,
                                                note=f"Points updated from CSV import (was {old_balance}, now {points_balance})"
                                            )
                                            db.add(ledger_entry)
                                            imported += 1
                                        else:
                                            skipped += 1
                                    else:
                                        skipped += 1
                            except Exception as e:
                                errors.append(f"Row {idx + 2}: {str(e)}")
                                skipped += 1
                        
                        db.commit()
                        if errors:
                            st.warning(f"Imported {imported} members. Skipped {skipped} rows. Errors: {len(errors)}")
                            for error in errors[:5]:  # Show first 5 errors
                                st.caption(error)
                        else:
                            st.success(f"✅ Successfully imported {imported} members. Skipped {skipped} (duplicates or invalid rows).")
                        st.rerun()
                else:
                    st.error(f"CSV must contain at least these columns: {', '.join(required_cols)}")
                    st.info("Available columns in your CSV: " + ", ".join(df.columns.tolist()))
            except Exception as e:
                st.error(f"Error reading CSV: {str(e)}")
    
    with col_export:
        st.subheader("📤 Export Members")
        members = db.query(Member).all()
        st.write(f"**{len(members)} members** available for export")
        
        # Create CSV data
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['name', 'phone', 'email', 'channel_preference', 'opted_in', 'points_balance', 'created_at'])
        
        # Write data
        for member in members:
            writer.writerow([
                member.name or '',
                member.phone or '',
                member.email or '',
                member.channel_preference or 'SMS',
                'Yes' if member.opted_in else 'No',
                member.points_balance,
                member.created_at.strftime('%Y-%m-%d %H:%M:%S') if member.created_at else ''
            ])
        
        csv_string = output.getvalue()
        output.close()
        
        st.download_button(
            label="⬇️ Download CSV File",
            data=csv_string,
            file_name=f"members_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            key="download_csv"
        )
    
    st.divider()
    
    # Add Member
    with st.expander("➕ Add Member", expanded=False):
        with st.form("add_member_form"):
            name = st.text_input("Name *", key="add_name")
            phone = st.text_input("Phone", key="add_phone")
            email = st.text_input("Email", key="add_email")
            channel = st.selectbox("Channel Preference", ["SMS", "EMAIL", "NONE"], key="add_channel")
            opted_in = st.checkbox("Opted in", value=True, key="add_opted")
            
            if st.form_submit_button("Add Member"):
                if name:
                    member = Member(
                        name=name,
                        phone=phone or None,
                        email=email or None,
                        channel_preference=channel,
                        opted_in=opted_in
                    )
                    db.add(member)
                    db.commit()
                    st.success(f"Member {name} added!")
                    st.rerun()
                else:
                    st.error("Name is required")
    
    # Search
    search_term = st.text_input("🔍 Search by name, phone, or email", key="member_search")
    
    # Members Table
    query = db.query(Member)
    if search_term:
        query = query.filter(
            sqlalchemy.or_(
                Member.name.contains(search_term),
                Member.phone.contains(search_term),
                Member.email.contains(search_term)
            )
        )
    
    members = query.order_by(Member.created_at.desc()).all()
    
    if members:
        st.write(f"**{len(members)} results**")
        
        for member in members:
            with st.container():
                cols = st.columns([3, 2, 2, 1, 1, 1])
                cols[0].write(f"**{member.name}**")
                cols[1].write(member.phone or "-")
                cols[2].write(member.email or "-")
                cols[3].write(f"{member.points_balance} pts")
                cols[4].write("SMS" if member.channel_preference == "SMS" else "Email" if member.channel_preference == "EMAIL" else "-")
                cols[5].write("✓" if member.opted_in else "✗")
                
                col_btn1, col_btn2 = st.columns([1, 1])
                with col_btn1:
                    if st.button("View Details", key=f"view_{member.id}"):
                        st.session_state.selected_member = member.id
                        st.rerun()
                with col_btn2:
                    if st.button("🗑️ Delete", key=f"delete_{member.id}", type="secondary"):
                        st.session_state[f"confirm_delete_{member.id}"] = True
                        st.rerun()
                
                # Confirmation dialog
                if st.session_state.get(f"confirm_delete_{member.id}", False):
                    st.warning(f"⚠️ Are you sure you want to delete {member.name}? This will also delete all their activity history. This action cannot be undone.")
                    col_yes, col_no = st.columns(2)
                    with col_yes:
                        if st.button("Yes, Delete", key=f"yes_delete_{member.id}", type="primary"):
                            # Delete related records first
                            db.query(ActivityLedger).filter(ActivityLedger.member_id == member.id).delete()
                            db.query(Redemption).filter(Redemption.member_id == member.id).delete()
                            # Delete the member
                            db.delete(member)
                            db.commit()
                            st.success(f"Member {member.name} deleted successfully")
                            st.session_state[f"confirm_delete_{member.id}"] = False
                            if st.session_state.selected_member == member.id:
                                st.session_state.selected_member = None
                            st.rerun()
                    with col_no:
                        if st.button("Cancel", key=f"no_delete_{member.id}"):
                            st.session_state[f"confirm_delete_{member.id}"] = False
                            st.rerun()
                
                st.divider()
    else:
        st.info("No members found")
    
    # Member Detail View
    if st.session_state.selected_member:
        st.divider()
        member = db.query(Member).filter(Member.id == st.session_state.selected_member).first()
        if member:
            st.subheader(f"Member: {member.name}")
            
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**Phone:** {member.phone or 'N/A'}")
                st.write(f"**Email:** {member.email or 'N/A'}")
                st.write(f"**Channel:** {member.channel_preference}")
                st.write(f"**Opted In:** {'Yes' if member.opted_in else 'No'}")
            
            with col2:
                st.metric("Points Balance", member.points_balance)
            
            st.divider()
            
            # Add Purchase
            st.subheader("Add Purchase")
            with st.form("add_purchase_form"):
                purchase_amount = st.number_input("Purchase Amount ($)", min_value=0.01, step=0.01, key="purchase_amt")
                note = st.text_input("Note (optional)", key="purchase_note")
                
                if st.form_submit_button("Add Purchase"):
                    if add_points_to_member(db, member.id, purchase_amount, note):
                        st.success(f"Added {int(purchase_amount)} points for ${purchase_amount:.2f} purchase!")
                        st.rerun()
            
            # Redeem Points
            st.subheader("Redeem Points")
            with st.form("redeem_points_form"):
                redeem_points = st.number_input("Points to Redeem", min_value=1, step=1, key="redeem_pts", value=100)
                redeem_note = st.text_input("Note (optional)", key="redeem_note")
                
                if st.form_submit_button("Redeem"):
                    if redeem_points(db, member.id, redeem_points, redeem_note):
                        st.success(f"Redeemed {redeem_points} points!")
                        st.rerun()
                    else:
                        st.error("Insufficient points or member not found")
            
            # Recent Activity
            st.subheader("Recent Activity")
            activities = db.query(ActivityLedger).filter(
                ActivityLedger.member_id == member.id
            ).order_by(ActivityLedger.ts.desc()).limit(20).all()
            
            if activities:
                for activity in activities:
                    st.write(f"**{activity.ts.strftime('%Y-%m-%d %H:%M')}** - {activity.type} - {activity.points_change:+d} pts")
                    if activity.note:
                        st.caption(activity.note)
                    st.divider()
            else:
                st.info("No activity yet")
            
            st.divider()
            
            # Delete Member Section
            st.subheader("⚠️ Danger Zone")
            with st.expander("Delete Member", expanded=False):
                st.warning(f"**Warning:** Deleting {member.name} will permanently remove their account and all activity history. This action cannot be undone.")
                
                delete_confirm = st.text_input(f"Type '{member.name}' to confirm deletion", key="delete_confirm_text")
                
                if st.button("🗑️ Delete Member", key="delete_member_btn", type="primary"):
                    if delete_confirm == member.name:
                        # Delete related records first
                        db.query(ActivityLedger).filter(ActivityLedger.member_id == member.id).delete()
                        db.query(Redemption).filter(Redemption.member_id == member.id).delete()
                        # Delete the member
                        member_name = member.name
                        db.delete(member)
                        db.commit()
                        st.success(f"Member {member_name} deleted successfully")
                        st.session_state.selected_member = None
                        st.rerun()
                    else:
                        st.error(f"Confirmation text does not match. Please type '{member.name}' exactly to confirm.")
            
            st.divider()
            
            if st.button("Close Details"):
                st.session_state.selected_member = None
                st.rerun()
    
    db.close()

# Activity Page
elif page == "Activity":
    st.title("Activity")
    
    db = get_db_session()
    
    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        date_from = st.date_input("From Date", value=date.today() - timedelta(days=30))
    with col2:
        date_to = st.date_input("To Date", value=date.today())
    with col3:
        search_phone = st.text_input("Search by phone #", key="activity_phone")
    
    # Summary Cards
    st.divider()
    col1, col2, col3 = st.columns(3)
    
    date_from_dt = datetime.combine(date_from, datetime.min.time())
    date_to_dt = datetime.combine(date_to, datetime.max.time())
    
    earned = db.query(ActivityLedger).filter(
        ActivityLedger.type == ActivityType.EARN.value,
        ActivityLedger.ts >= date_from_dt,
        ActivityLedger.ts <= date_to_dt
    ).count()
    
    redeemed = db.query(ActivityLedger).filter(
        ActivityLedger.type == ActivityType.REDEEM.value,
        ActivityLedger.ts >= date_from_dt,
        ActivityLedger.ts <= date_to_dt
    ).count()
    
    col1.metric("Points earned", earned)
    col2.metric("Rewards redeemed", redeemed)
    col3.metric("Unusual activity", 0)
    
    st.divider()
    
    # Activity Table
    # If searching by phone, get all activities for matching members (ignore date range)
    # Otherwise, filter by date range
    if search_phone and search_phone.strip():
        # Normalize search term - remove formatting
        search_normalized = search_phone.replace("(", "").replace(")", "").replace("-", "").replace(" ", "").replace(".", "").strip()
        
        # First, find all members matching this phone
        all_members = db.query(Member).filter(Member.phone.isnot(None)).all()
        matching_member_ids = []
        for member in all_members:
            phone_normalized = member.phone.replace("(", "").replace(")", "").replace("-", "").replace(" ", "").replace(".", "").strip()
            if search_normalized in phone_normalized or search_phone.strip() in member.phone:
                matching_member_ids.append(member.id)
        
        if matching_member_ids:
            st.info(f"Found {len(matching_member_ids)} member(s) with phone matching '{search_phone}'")
            # Get all activities for matching members (ignore date range when searching)
            query = db.query(ActivityLedger).filter(
                ActivityLedger.member_id.in_(matching_member_ids)
            )
            activities = query.order_by(ActivityLedger.ts.desc()).limit(1000).all()
        else:
            st.warning(f"No members found with phone matching '{search_phone}'")
            activities = []
    else:
        # Normal date range filtering
        query = db.query(ActivityLedger).filter(
            ActivityLedger.ts >= date_from_dt,
            ActivityLedger.ts <= date_to_dt
        )
        activities = query.order_by(ActivityLedger.ts.desc()).limit(1000).all()
    
    st.write(f"**{len(activities)} results**")
    
    for activity in activities:
        member = db.query(Member).filter(Member.id == activity.member_id).first()
        cols = st.columns(5)
        cols[0].write(activity.ts.strftime("%b %d %I:%M %p"))
        cols[1].write(activity.type)
        cols[2].write(f"{activity.points_change:+d} pts")
        cols[3].write(member.name if member else "-")
        cols[4].write(member.phone if member else "-")
        if activity.note:
            st.caption(activity.note)
        st.divider()
    
    db.close()

# Promotions Page
elif page == "Campaigns - Promotions":
    st.title("Promotions")
    
    db = get_db_session()
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("Create Promotion")
        
        with st.form("promotion_form"):
            offer_desc = st.text_input("Offer description", max_chars=50, key="promo_desc")
            st.caption(f"{len(offer_desc)}/50")
            
            col_date1, col_date2 = st.columns(2)
            with col_date1:
                start_date = st.date_input("Start date", key="promo_start")
            with col_date2:
                end_date = st.date_input("End date", key="promo_end", min_value=start_date)
            
            if end_date and start_date:
                days_diff = (end_date - start_date).days
                if days_diff > 30:
                    st.warning("End date cannot be more than 30 days from start date")
                    end_date = start_date + timedelta(days=30)
            
            message = st.text_area("Message", max_chars=290, key="promo_msg", height=100)
            st.caption(f"{len(message)}/290")
            
            send_mode = st.radio("Send mode", ["Send immediately", "Schedule for later"], key="promo_mode")
            
            scheduled_ts = None
            if send_mode == "Schedule for later":
                sched_date = st.date_input("Schedule date", key="promo_sched_date")
                sched_time = st.time_input("Schedule time", key="promo_sched_time")
                scheduled_ts = datetime.combine(sched_date, sched_time)
            
            if st.form_submit_button("Save Promotion"):
                if offer_desc and message and start_date and end_date:
                    promo = Promotion(
                        offer_description=offer_desc,
                        start_date=start_date,
                        end_date=end_date,
                        message=message,
                        send_mode=SendMode.NOW.value if send_mode == "Send immediately" else SendMode.SCHEDULE_LATER.value,
                        scheduled_ts=scheduled_ts
                    )
                    db.add(promo)
                    db.flush()
                    
                    # Send SMS if "Send immediately" and SMS is enabled
                    sms_enabled = st.session_state.get('sms_enabled', True)
                    sent_count = 0
                    failed_count = 0
                    
                    if send_mode == "Send immediately" and sms_enabled and twilio_client:
                        # Get opted-in SMS members
                        members = db.query(Member).filter(
                            Member.opted_in == True,
                            Member.channel_preference == "SMS",
                            Member.phone.isnot(None)
                        ).all()
                        
                        # Build message text
                        message_text = f"{offer_desc}\n\n{message}"
                        if len(message_text) > 1600:  # Twilio limit
                            message_text = message_text[:1597] + "..."
                        
                        # Send to each member
                        for member in members:
                            success, result = send_sms_via_twilio(member.phone, message_text)
                            if success:
                                sent_count += 1
                            else:
                                failed_count += 1
                        
                        # Log send
                        send_log = SendLog(
                            kind=SendKind.PROMOTION.value,
                            kind_id=promo.id,
                            audience=Audience.SMS_ONLY.value,
                            recipients_count=sent_count
                        )
                        db.add(send_log)
                    
                    db.commit()
                    
                    if send_mode == "Send immediately" and sms_enabled and twilio_client:
                        if failed_count == 0:
                            st.success(f"✅ Promotion created and sent via SMS to {sent_count} recipients!")
                        else:
                            st.warning(f"⚠️ Promotion created. Sent to {sent_count} recipients, {failed_count} failed")
                    else:
                        st.success("Promotion created!")
                    st.rerun()
                else:
                    st.error("Please fill in all required fields")
    
    with col2:
        st.subheader("Phone Preview")
        preview_msg = st.session_state.get("promo_msg", "")
        if preview_msg:
            st.markdown("""
            <div style="border: 2px solid #ddd; border-radius: 20px; padding: 20px; background: #f5f5f5; max-width: 300px;">
                <div style="background: white; border-radius: 10px; padding: 15px; margin-bottom: 10px;">
                    <div style="font-weight: bold; margin-bottom: 5px;">Teton Running</div>
                    <div style="color: #666;">""" + preview_msg.replace("\n", "<br>") + """</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.info("Enter a message to see preview")
    
    st.divider()
    
    # Promotions List
    st.subheader("Promotions")
    promotions = db.query(Promotion).order_by(Promotion.created_at.desc()).all()
    
    if promotions:
        for promo in promotions:
            with st.expander(f"{promo.offer_description} - {promo.start_date} to {promo.end_date}"):
                st.write(f"**Message:** {promo.message}")
                st.write(f"**Status:** {promo.send_mode}")
                if promo.scheduled_ts:
                    st.write(f"**Scheduled:** {promo.scheduled_ts}")
    else:
        st.info("No promotions yet")
    
    db.close()

# Campaigns Page
elif page == "Campaigns - Campaigns" or page == "Campaigns - AutoPilot":
    st.title("Campaigns" if "Campaigns" in page else "AutoPilot")
    
    db = get_db_session()
    
    # Add Campaign
    with st.expander("➕ Add Campaign", expanded=False):
        with st.form("add_campaign_form"):
            campaign_type = st.selectbox("Type", [
                "Acquisition", "Signup Reward", "First Visit", "Review Boost",
                "Growth", "At Risk", "Lapsed", "Lost", "Birthday"
            ], key="camp_type")
            reward = st.text_input("Reward", key="camp_reward")
            status = st.selectbox("Status", ["ACTIVE", "INACTIVE"], key="camp_status")
            
            if st.form_submit_button("Add Campaign"):
                campaign = Campaign(
                    type=campaign_type,
                    reward=reward or None,
                    status=status
                )
                db.add(campaign)
                db.commit()
                st.success("Campaign added!")
                st.rerun()
    
    # Campaigns Table
    campaigns = db.query(Campaign).order_by(Campaign.created_at.desc()).all()
    
    if campaigns:
        st.write("**Current campaigns**")
        for campaign in campaigns:
            cols = st.columns(6)
            
            # Toggle
            current_status = cols[0].checkbox("", value=campaign.status == CampaignStatus.ACTIVE.value, key=f"toggle_{campaign.id}")
            if current_status != (campaign.status == CampaignStatus.ACTIVE.value):
                campaign.status = CampaignStatus.ACTIVE.value if current_status else CampaignStatus.INACTIVE.value
                db.commit()
                st.rerun()
            
            cols[1].write(campaign.type)
            cols[2].write(campaign.reward or "--")
            cols[3].write(campaign.delivered)
            redemptions_str = f"{campaign.redemptions}"
            if campaign.delivered > 0:
                rate = (campaign.redemptions / campaign.delivered) * 100
                redemptions_str += f" ({rate:.1f}%)"
            cols[4].write(redemptions_str)
            cols[5].write(f"${campaign.revenue:.2f}" if campaign.revenue else "--")
            
            st.divider()
    else:
        st.info("No campaigns yet")
    
    db.close()

# Announcements Page
elif page == "Announcements" or page == "Campaigns - Announcements":
    st.title("Announcements")
    
    db = get_db_session()
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("Create Announcement")
        
        with st.form("announcement_form"):
            subject = st.text_input("Subject", max_chars=50, key="ann_subject")
            st.caption(f"{len(subject)}/50")
            
            body = st.text_area("Message", key="ann_body", height=200)
            
            image_file = st.file_uploader("Image (optional)", type=["jpg", "jpeg", "png"], key="ann_image")
            
            send_mode = st.radio("Send mode", ["Send immediately", "Schedule for later"], key="ann_mode")
            
            scheduled_ts = None
            if send_mode == "Schedule for later":
                sched_date = st.date_input("Schedule date", key="ann_sched_date")
                sched_time = st.time_input("Schedule time", key="ann_sched_time")
                scheduled_ts = datetime.combine(sched_date, sched_time)
            
            audience = st.selectbox("Audience", [
                "OPTED_IN_ONLY", "ALL_MEMBERS", "SMS_ONLY", "EMAIL_ONLY"
            ], key="ann_audience")
            
            if st.form_submit_button("Send"):
                if subject and body:
                    image_path = None
                    if image_file:
                        image_path = f"uploads/{datetime.now().timestamp()}_{image_file.name}"
                        with open(image_path, "wb") as f:
                            f.write(image_file.getbuffer())
                    
                    announcement = Announcement(
                        subject=subject,
                        body=body,
                        image_path=image_path,
                        send_mode=SendMode.NOW.value if send_mode == "Send immediately" else SendMode.SCHEDULE_LATER.value,
                        scheduled_ts=scheduled_ts
                    )
                    db.add(announcement)
                    db.flush()
                    
                    # Calculate recipients
                    member_query = db.query(Member)
                    if audience == Audience.OPTED_IN_ONLY.value:
                        member_query = member_query.filter(Member.opted_in == True)
                    elif audience == Audience.SMS_ONLY.value:
                        member_query = member_query.filter(Member.channel_preference == "SMS", Member.opted_in == True)
                    elif audience == Audience.EMAIL_ONLY.value:
                        member_query = member_query.filter(Member.channel_preference == "EMAIL", Member.opted_in == True)
                    
                    recipients = member_query.all()
                    recipients_count = len(recipients)
                    
                    # Send SMS messages if enabled
                    sms_enabled = st.session_state.get('sms_enabled', True)
                    sent_count = 0
                    failed_count = 0
                    
                    if sms_enabled and twilio_client:
                        # Build message text
                        message_text = f"{subject}\n\n{body}"
                        if len(message_text) > 1600:  # Twilio limit is 1600 chars
                            message_text = message_text[:1597] + "..."
                        
                        # Send to each recipient
                        for member in recipients:
                            # Send SMS if member has phone and:
                            # - Audience is SMS_ONLY, OR
                            # - Member's channel preference is SMS, OR
                            # - Audience is ALL_MEMBERS/OPTED_IN_ONLY and member has phone (default to SMS)
                            should_send_sms = False
                            if member.phone:
                                if audience == Audience.SMS_ONLY.value:
                                    should_send_sms = True
                                elif member.channel_preference == "SMS":
                                    should_send_sms = True
                                elif audience in [Audience.ALL_MEMBERS.value, Audience.OPTED_IN_ONLY.value]:
                                    # For ALL_MEMBERS or OPTED_IN_ONLY, send SMS if they have a phone
                                    should_send_sms = True
                            
                            if should_send_sms:
                                normalized_phone = normalize_phone(member.phone)
                                success, result = send_sms_via_twilio(member.phone, message_text)
                                if success:
                                    sent_count += 1
                                else:
                                    failed_count += 1
                                    st.warning(f"Failed to send to {member.name} ({normalized_phone}): {result}")
                    
                    announcement.delivered = sent_count if sms_enabled else recipients_count
                    
                    # Log send
                    send_log = SendLog(
                        kind=SendKind.ANNOUNCEMENT.value,
                        kind_id=announcement.id,
                        audience=audience,
                        recipients_count=recipients_count
                    )
                    db.add(send_log)
                    db.commit()
                    
                    if sms_enabled and twilio_client:
                        if failed_count == 0:
                            st.success(f"✅ Announcement sent via SMS to {sent_count} recipients!")
                        else:
                            st.warning(f"⚠️ Sent to {sent_count} recipients, {failed_count} failed")
                    else:
                        st.success(f"Announcement logged for {recipients_count} recipients (SMS disabled)")
                    st.rerun()
                else:
                    st.error("Subject and message are required")
    
    with col2:
        st.subheader("Phone Preview")
        preview_subject = st.session_state.get("ann_subject", "")
        preview_body = st.session_state.get("ann_body", "")
        
        if preview_subject or preview_body:
            preview_html = f"""
            <div style="border: 2px solid #ddd; border-radius: 20px; padding: 20px; background: #f5f5f5; max-width: 300px;">
                <div style="background: white; border-radius: 10px; padding: 15px;">
                    <div style="font-weight: bold; margin-bottom: 5px;">{preview_subject or 'Subject'}</div>
                    <div style="color: #666; white-space: pre-wrap;">{preview_body or 'Message...'}</div>
                </div>
            </div>
            """
            st.markdown(preview_html, unsafe_allow_html=True)
            
            if st.session_state.get("ann_image"):
                st.image(st.session_state.ann_image, width=250)
        else:
            st.info("Enter subject and message to see preview")
    
    st.divider()
    
    # Announcements List
    st.subheader("Announcements")
    announcements = db.query(Announcement).order_by(Announcement.created_at.desc()).all()
    
    if announcements:
        for ann in announcements:
            with st.expander(f"{ann.subject} - {ann.created_at.strftime('%Y-%m-%d %H:%M')}"):
                st.write(ann.body)
                if ann.image_path and os.path.exists(ann.image_path):
                    st.image(ann.image_path, width=300)
                st.write(f"**Delivered:** {ann.delivered}")
                st.write(f"**Status:** {ann.send_mode}")
    else:
        st.info("No announcements yet")
    
    db.close()

# Rewards Management Page
elif page == "Rewards":
    st.title("Rewards Management")
    
    db = get_db_session()
    
    # Create New Reward
    with st.expander("➕ Create New Reward", expanded=False):
        with st.form("create_reward_form"):
            reward_name = st.text_input("Reward Name *", key="reward_name", placeholder="e.g., Free Pair of Socks")
            points_required = st.number_input("Points Required *", min_value=1, step=1, key="reward_points", value=500)
            description = st.text_area("Description (optional)", key="reward_desc", placeholder="Additional details about this reward")
            active = st.checkbox("Active", value=True, key="reward_active")
            
            if st.form_submit_button("Create Reward"):
                if reward_name:
                    reward = Reward(
                        name=reward_name,
                        points_required=points_required,
                        description=description or None,
                        active=active
                    )
                    db.add(reward)
                    db.commit()
                    st.success(f"Reward '{reward_name}' created!")
                    st.rerun()
                else:
                    st.error("Reward name is required")
    
    st.divider()
    
    # List All Rewards
    st.subheader("All Rewards")
    rewards = db.query(Reward).order_by(Reward.points_required.asc()).all()
    
    if rewards:
        for reward in rewards:
            with st.container():
                cols = st.columns([3, 1, 1, 1])
                cols[0].write(f"**{reward.name}**")
                if reward.description:
                    cols[0].caption(reward.description)
                cols[1].write(f"{reward.points_required} pts")
                cols[2].write("✅ Active" if reward.active else "❌ Inactive")
                
                # Toggle active status
                if cols[3].button("Toggle", key=f"toggle_{reward.id}"):
                    reward.active = not reward.active
                    db.commit()
                    st.rerun()
                
                # Delete button
                if st.button("Delete", key=f"delete_{reward.id}", type="secondary"):
                    db.delete(reward)
                    db.commit()
                    st.success(f"Reward '{reward.name}' deleted")
                    st.rerun()
                
                st.divider()
    else:
        st.info("No rewards created yet. Create your first reward above!")
    
    db.close()

# Placeholder Pages
else:
    st.title(page.replace(" - ", " → "))
    st.info("Coming soon...")
    st.write("This page is under development.")
