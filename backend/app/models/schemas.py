from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List

class CategoryBase(BaseModel):
    name: str
    description: Optional[str] = None
    color: Optional[str] = "#3b82f6"

class CategoryCreate(CategoryBase):
    pass

class Category(CategoryBase):
    id: int

    class Config:
        from_attributes = True

class TransactionBase(BaseModel):
    date: datetime
    description: str
    amount: float
    category_id: Optional[int] = None
    raw_category: Optional[str] = None
    source: Optional[str] = None

class TransactionCreate(TransactionBase):
    pass

class Transaction(TransactionBase):
    id: int
    created_at: datetime
    category: Optional[Category] = None

    class Config:
        from_attributes = True

class UploadResponse(BaseModel):
    id: int
    filename: str
    upload_date: datetime
    file_type: str
    status: str
    transactions_count: int

    class Config:
        from_attributes = True

class AnalyticsResponse(BaseModel):
    total_expenses: float
    total_income: float
    net: float
    by_category: List[dict]
    by_period: List[dict]
