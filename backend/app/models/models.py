from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    description = Column(Text, nullable=True)
    color = Column(String, default="#3b82f6")

    transactions = relationship("Transaction", back_populates="category")

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(DateTime, index=True)
    description = Column(Text)
    amount = Column(Float)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    raw_category = Column(String, nullable=True)  # Original category from LLM
    source = Column(String, nullable=True)  # Which file/upload it came from
    created_at = Column(DateTime, default=datetime.utcnow)

    category = relationship("Category", back_populates="transactions")

class Upload(Base):
    __tablename__ = "uploads"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String)
    upload_date = Column(DateTime, default=datetime.utcnow)
    file_type = Column(String)  # csv, pdf, xlsx
    status = Column(String, default="processing")  # processing, completed, failed
    transactions_count = Column(Integer, default=0)
