# Teton Running Loyalty Dashboard

A local-only MVP of a FiveStars-style loyalty dashboard for managing customer rewards, promotions, and campaigns.

## Features

- **Members Management**: Add members, track points, record purchases
- **Activity Ledger**: View all points transactions
- **Promotions**: Create and schedule promotional offers
- **Campaigns**: Manage automated campaigns with active/inactive toggles
- **Announcements**: Create and send announcements to members

## Setup

### Prerequisites

- Python 3.11 or higher
- pip

### Installation

1. Create a virtual environment (recommended):
```bash
python -m venv venv
venv\Scripts\activate  # On Windows
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
streamlit run app.py
```

The app will open in your default browser at `http://localhost:8501`

## Database

The SQLite database (`app.db`) will be automatically created on first run in the project directory.

## Project Structure

```
.
├── app.py              # Main Streamlit application
├── db.py               # Database models and helpers
├── requirements.txt    # Python dependencies
├── README.md          # This file
├── app.db             # SQLite database (created automatically)
└── uploads/           # Uploaded images (created automatically)
```

## Usage

### Adding a Purchase

1. Go to **Members** page
2. Click on a member row to open detail view
3. Enter purchase amount in "Add Purchase" section
4. Points are automatically calculated (1 point per $1 spent)

### Creating a Promotion

1. Go to **Campaigns** → **Promotions**
2. Fill in offer description, dates, and message
3. Preview on the phone mockup
4. Choose to send immediately or schedule
5. Click "Save Promotion"

### Managing Campaigns

1. Go to **Campaigns** → **Campaigns**
2. Toggle campaigns active/inactive
3. Create new campaigns with the "Add Campaign" button

### Sending Announcements

1. Go to **Campaigns** → **Announcements**
2. Enter subject and message
3. Optionally upload an image
4. Preview on phone mockup
5. Click "Send" to log the send event

## Notes

- This is a local-only MVP with no real SMS/email delivery
- All "sends" are logged to the database but don't actually send messages
- Images are stored locally in the `uploads/` folder
- The database is SQLite and stored in the project directory
