import pandas as pd
import PyPDF2
from typing import List, Dict
from datetime import datetime
import io
import re

class FileParser:
    @staticmethod
    def parse_csv(file_content: bytes) -> List[Dict]:
        """
        Parse CSV file and extract transactions.
        Assumes common formats from banks.
        """
        try:
            df = pd.read_csv(io.BytesIO(file_content))

            # Normalize column names (remove extra spaces, lowercase)
            df.columns = df.columns.str.strip().str.lower()

            # Try to identify date, description, and amount columns
            date_col = FileParser._find_column(df, ['date', 'transaction date', 'posting date', 'trans date'])
            desc_col = FileParser._find_column(df, ['description', 'memo', 'payee', 'merchant', 'details'])
            amount_col = FileParser._find_column(df, ['amount', 'transaction amount', 'debit', 'credit'])

            if not all([date_col, desc_col, amount_col]):
                # Fallback: assume first 3 columns are date, description, amount
                if len(df.columns) >= 3:
                    date_col, desc_col, amount_col = df.columns[0], df.columns[1], df.columns[2]
                else:
                    raise ValueError("Could not identify required columns")

            transactions = []
            for _, row in df.iterrows():
                try:
                    # Parse date
                    date_str = str(row[date_col])
                    trans_date = pd.to_datetime(date_str).to_pydatetime()

                    # Parse amount
                    amount_str = str(row[amount_col]).replace('$', '').replace(',', '').strip()
                    # Handle parentheses for negative numbers
                    if '(' in amount_str and ')' in amount_str:
                        amount_str = '-' + amount_str.replace('(', '').replace(')', '')

                    amount = float(amount_str)

                    transactions.append({
                        'date': trans_date,
                        'description': str(row[desc_col]),
                        'amount': amount
                    })
                except Exception as e:
                    print(f"Error parsing row: {e}")
                    continue

            return transactions
        except Exception as e:
            print(f"Error parsing CSV: {e}")
            return []

    @staticmethod
    def parse_excel(file_content: bytes) -> List[Dict]:
        """
        Parse Excel file and extract transactions.
        """
        try:
            df = pd.read_excel(io.BytesIO(file_content))
            # Normalize column names
            df.columns = df.columns.str.strip().str.lower()

            date_col = FileParser._find_column(df, ['date', 'transaction date', 'posting date', 'trans date'])
            desc_col = FileParser._find_column(df, ['description', 'memo', 'payee', 'merchant', 'details'])
            amount_col = FileParser._find_column(df, ['amount', 'transaction amount', 'debit', 'credit'])

            if not all([date_col, desc_col, amount_col]):
                if len(df.columns) >= 3:
                    date_col, desc_col, amount_col = df.columns[0], df.columns[1], df.columns[2]
                else:
                    raise ValueError("Could not identify required columns")

            transactions = []
            for _, row in df.iterrows():
                try:
                    trans_date = pd.to_datetime(str(row[date_col])).to_pydatetime()
                    amount_str = str(row[amount_col]).replace('$', '').replace(',', '').strip()

                    if '(' in amount_str and ')' in amount_str:
                        amount_str = '-' + amount_str.replace('(', '').replace(')', '')

                    amount = float(amount_str)

                    transactions.append({
                        'date': trans_date,
                        'description': str(row[desc_col]),
                        'amount': amount
                    })
                except Exception as e:
                    print(f"Error parsing row: {e}")
                    continue

            return transactions
        except Exception as e:
            print(f"Error parsing Excel: {e}")
            return []

    @staticmethod
    def parse_pdf(file_content: bytes, llm_service=None) -> List[Dict]:
        """
        Parse PDF file and extract transactions using LLM.
        """
        try:
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_content))
            text = ""

            for page in pdf_reader.pages:
                text += page.extract_text()

            # Use LLM to extract structured data if available
            if llm_service:
                transactions = llm_service.extract_transactions_from_text(text)
                # Convert date strings to datetime objects
                for txn in transactions:
                    if isinstance(txn.get('date'), str):
                        try:
                            txn['date'] = datetime.strptime(txn['date'], '%Y-%m-%d')
                        except:
                            txn['date'] = datetime.now()
                return transactions
            else:
                # Fallback: try regex pattern matching
                return FileParser._extract_with_regex(text)

        except Exception as e:
            print(f"Error parsing PDF: {e}")
            return []

    @staticmethod
    def _extract_with_regex(text: str) -> List[Dict]:
        """
        Fallback method to extract transactions using regex patterns.
        """
        transactions = []
        # Pattern: date (various formats), description, amount
        # This is a simplified pattern and may need adjustment based on actual statements
        pattern = r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\s+(.+?)\s+[\$]?([\d,]+\.\d{2})'

        matches = re.finditer(pattern, text)
        for match in matches:
            try:
                date_str, description, amount_str = match.groups()
                trans_date = pd.to_datetime(date_str).to_pydatetime()
                amount = float(amount_str.replace(',', ''))

                transactions.append({
                    'date': trans_date,
                    'description': description.strip(),
                    'amount': -amount  # Assume expenses by default
                })
            except Exception as e:
                continue

        return transactions

    @staticmethod
    def _find_column(df: pd.DataFrame, possible_names: List[str]) -> str:
        """
        Find a column in dataframe by checking multiple possible names.
        """
        for col in df.columns:
            if any(name in col for name in possible_names):
                return col
        return None
