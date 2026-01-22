from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Float, Date, Enum as SQLEnum
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from sqlalchemy.sql import func
from datetime import datetime
import enum

Base = declarative_base()

# Enums
class ChannelPreference(str, enum.Enum):
    SMS = "SMS"
    EMAIL = "EMAIL"
    NONE = "NONE"

class ActivityType(str, enum.Enum):
    EARN = "EARN"
    REDEEM = "REDEEM"
    ADJUST = "ADJUST"

class SendMode(str, enum.Enum):
    NOW = "NOW"
    SCHEDULE_LATER = "SCHEDULE_LATER"

class CampaignStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"

class SendKind(str, enum.Enum):
    PROMOTION = "PROMOTION"
    ANNOUNCEMENT = "ANNOUNCEMENT"

class Audience(str, enum.Enum):
    ALL_MEMBERS = "ALL_MEMBERS"
    OPTED_IN_ONLY = "OPTED_IN_ONLY"
    SMS_ONLY = "SMS_ONLY"
    EMAIL_ONLY = "EMAIL_ONLY"

# Models
class Member(Base):
    __tablename__ = "members"
    
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    phone = Column(String)
    email = Column(String)
    channel_preference = Column(String, default=ChannelPreference.SMS.value)
    opted_in = Column(Boolean, default=True)
    points_balance = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    activities = relationship("ActivityLedger", back_populates="member", order_by="ActivityLedger.ts.desc()")

class ActivityLedger(Base):
    __tablename__ = "activity_ledger"
    
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    ts = Column(DateTime, default=datetime.utcnow, nullable=False)
    type = Column(String, nullable=False)
    dollars_spent = Column(Float)
    points_change = Column(Integer, nullable=False)
    note = Column(Text)
    
    member = relationship("Member", back_populates="activities")

class Promotion(Base):
    __tablename__ = "promotions"
    
    id = Column(Integer, primary_key=True)
    offer_description = Column(String(50), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    message = Column(String(290), nullable=False)
    send_mode = Column(String, default=SendMode.NOW.value)
    scheduled_ts = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

class Campaign(Base):
    __tablename__ = "campaigns"
    
    id = Column(Integer, primary_key=True)
    status = Column(String, default=CampaignStatus.INACTIVE.value)
    type = Column(String, nullable=False)
    reward = Column(String)
    delivered = Column(Integer, default=0)
    redemptions = Column(Integer, default=0)
    revenue = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)

class Announcement(Base):
    __tablename__ = "announcements"
    
    id = Column(Integer, primary_key=True)
    subject = Column(String(50), nullable=False)
    body = Column(Text, nullable=False)
    image_path = Column(String)
    send_mode = Column(String, default=SendMode.NOW.value)
    scheduled_ts = Column(DateTime)
    delivered = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

class SendLog(Base):
    __tablename__ = "send_log"
    
    id = Column(Integer, primary_key=True)
    ts = Column(DateTime, default=datetime.utcnow, nullable=False)
    kind = Column(String, nullable=False)
    kind_id = Column(Integer, nullable=False)
    audience = Column(String, default=Audience.OPTED_IN_ONLY.value)
    recipients_count = Column(Integer, default=0)

class Reward(Base):
    __tablename__ = "rewards"
    
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    points_required = Column(Integer, nullable=False)
    description = Column(Text)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Redemption(Base):
    __tablename__ = "redemptions"
    
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    reward_id = Column(Integer, ForeignKey("rewards.id"), nullable=False)
    points_spent = Column(Integer, nullable=False)
    redeemed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    member = relationship("Member")
    reward = relationship("Reward")

# Database setup
engine = create_engine("sqlite:///app.db", echo=False)
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
