from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
from ..models.database import get_db
from ..models import models, schemas
from ..services.llm_service import LLMService
from ..services.file_parser import FileParser
import sqlalchemy

router = APIRouter()
llm_service = LLMService()
file_parser = FileParser()

@router.post("/upload", response_model=schemas.UploadResponse)
async def upload_statement(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a bank statement (CSV, Excel, or PDF) and parse transactions.
    """
    # Validate file type
    allowed_extensions = ['.csv', '.xlsx', '.xls', '.pdf']
    file_ext = None
    for ext in allowed_extensions:
        if file.filename.lower().endswith(ext):
            file_ext = ext
            break

    if not file_ext:
        raise HTTPException(status_code=400, detail="Invalid file type. Supported: CSV, Excel, PDF")

    # Read file content
    content = await file.read()

    # Create upload record
    upload = models.Upload(
        filename=file.filename,
        file_type=file_ext[1:],  # Remove the dot
        status="processing"
    )
    db.add(upload)
    db.commit()
    db.refresh(upload)

    try:
        # Parse file based on type
        if file_ext == '.csv':
            transactions = file_parser.parse_csv(content)
        elif file_ext in ['.xlsx', '.xls']:
            transactions = file_parser.parse_excel(content)
        elif file_ext == '.pdf':
            transactions = file_parser.parse_pdf(content, llm_service)
        else:
            raise ValueError("Unsupported file type")

        # Process and categorize transactions
        for txn_data in transactions:
            # Get or create category using LLM
            category_name = llm_service.categorize_transaction(
                txn_data['description'],
                txn_data['amount']
            )

            # Get or create category in database
            category = db.query(models.Category).filter(
                models.Category.name == category_name
            ).first()

            if not category:
                category = models.Category(name=category_name)
                db.add(category)
                db.commit()
                db.refresh(category)

            # Create transaction
            transaction = models.Transaction(
                date=txn_data['date'],
                description=txn_data['description'],
                amount=txn_data['amount'],
                category_id=category.id,
                raw_category=category_name,
                source=file.filename
            )
            db.add(transaction)

        db.commit()

        # Update upload status
        upload.status = "completed"
        upload.transactions_count = len(transactions)
        db.commit()
        db.refresh(upload)

        return upload

    except Exception as e:
        upload.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")

@router.get("/transactions", response_model=List[schemas.Transaction])
def get_transactions(
    skip: int = 0,
    limit: int = 100,
    category_id: Optional[int] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db)
):
    """
    Get transactions with optional filters.
    """
    query = db.query(models.Transaction)

    if category_id:
        query = query.filter(models.Transaction.category_id == category_id)

    if start_date:
        query = query.filter(models.Transaction.date >= start_date)

    if end_date:
        query = query.filter(models.Transaction.date <= end_date)

    transactions = query.order_by(models.Transaction.date.desc()).offset(skip).limit(limit).all()
    return transactions

@router.get("/categories", response_model=List[schemas.Category])
def get_categories(db: Session = Depends(get_db)):
    """
    Get all categories.
    """
    return db.query(models.Category).all()

@router.post("/categories", response_model=schemas.Category)
def create_category(category: schemas.CategoryCreate, db: Session = Depends(get_db)):
    """
    Create a new category.
    """
    db_category = models.Category(**category.dict())
    db.add(db_category)
    db.commit()
    db.refresh(db_category)
    return db_category

@router.get("/analytics", response_model=schemas.AnalyticsResponse)
def get_analytics(
    period: str = Query("month", regex="^(week|month|quarter|year)$"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db)
):
    """
    Get analytics for expenses and income.
    Period can be: week, month, quarter, year
    """
    # Set default date range if not provided
    if not end_date:
        end_date = datetime.now()

    if not start_date:
        if period == "week":
            start_date = end_date - timedelta(days=7)
        elif period == "month":
            start_date = end_date - timedelta(days=30)
        elif period == "quarter":
            start_date = end_date - timedelta(days=90)
        elif period == "year":
            start_date = end_date - timedelta(days=365)

    # Get transactions in date range
    transactions = db.query(models.Transaction).filter(
        models.Transaction.date >= start_date,
        models.Transaction.date <= end_date
    ).all()

    # Calculate totals
    total_expenses = sum(txn.amount for txn in transactions if txn.amount < 0)
    total_income = sum(txn.amount for txn in transactions if txn.amount > 0)
    net = total_income + total_expenses

    # Group by category
    category_totals = {}
    for txn in transactions:
        if txn.category:
            cat_name = txn.category.name
            if cat_name not in category_totals:
                category_totals[cat_name] = 0
            category_totals[cat_name] += abs(txn.amount)

    by_category = [
        {"category": cat, "total": total}
        for cat, total in sorted(category_totals.items(), key=lambda x: x[1], reverse=True)
    ]

    # Group by time period
    by_period = []
    if period == "week":
        # Group by day
        period_groups = {}
        for txn in transactions:
            day_key = txn.date.strftime("%Y-%m-%d")
            if day_key not in period_groups:
                period_groups[day_key] = {"expenses": 0, "income": 0}

            if txn.amount < 0:
                period_groups[day_key]["expenses"] += abs(txn.amount)
            else:
                period_groups[day_key]["income"] += txn.amount

        by_period = [
            {"period": period, **values}
            for period, values in sorted(period_groups.items())
        ]

    elif period == "month":
        # Group by week
        period_groups = {}
        for txn in transactions:
            week_key = txn.date.strftime("%Y-W%U")
            if week_key not in period_groups:
                period_groups[week_key] = {"expenses": 0, "income": 0}

            if txn.amount < 0:
                period_groups[week_key]["expenses"] += abs(txn.amount)
            else:
                period_groups[week_key]["income"] += txn.amount

        by_period = [
            {"period": period, **values}
            for period, values in sorted(period_groups.items())
        ]

    elif period in ["quarter", "year"]:
        # Group by month
        period_groups = {}
        for txn in transactions:
            month_key = txn.date.strftime("%Y-%m")
            if month_key not in period_groups:
                period_groups[month_key] = {"expenses": 0, "income": 0}

            if txn.amount < 0:
                period_groups[month_key]["expenses"] += abs(txn.amount)
            else:
                period_groups[month_key]["income"] += txn.amount

        by_period = [
            {"period": period, **values}
            for period, values in sorted(period_groups.items())
        ]

    return {
        "total_expenses": abs(total_expenses),
        "total_income": total_income,
        "net": net,
        "by_category": by_category,
        "by_period": by_period
    }

@router.get("/uploads", response_model=List[schemas.UploadResponse])
def get_uploads(db: Session = Depends(get_db)):
    """
    Get all upload history.
    """
    return db.query(models.Upload).order_by(models.Upload.upload_date.desc()).all()

@router.put("/transactions/{transaction_id}/category")
def update_transaction_category(
    transaction_id: int,
    category_id: int,
    db: Session = Depends(get_db)
):
    """
    Manually update a transaction's category.
    """
    transaction = db.query(models.Transaction).filter(models.Transaction.id == transaction_id).first()
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    transaction.category_id = category_id
    db.commit()

    return {"message": "Category updated successfully"}
