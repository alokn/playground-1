import os
from openai import OpenAI
from typing import Dict, List
import json

class LLMService:
    def __init__(self):
        # Support both OpenAI API and local Ollama
        self.use_ollama = os.getenv("USE_OLLAMA", "false").lower() == "true"

        if self.use_ollama:
            # For Ollama, set base_url to local instance
            ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434/v1")
            self.client = OpenAI(
                base_url=ollama_url,
                api_key="ollama"  # Ollama doesn't need a real API key
            )
            self.model = os.getenv("OLLAMA_MODEL", "llama2")
        else:
            # Use OpenAI API
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable is required when not using Ollama")
            self.client = OpenAI(api_key=api_key)
            self.model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")

    def categorize_transaction(self, description: str, amount: float) -> str:
        """
        Use LLM to categorize a transaction based on its description and amount.
        """
        prompt = f"""Categorize the following transaction into ONE of these categories:
- Food & Dining
- Groceries
- Transportation
- Shopping
- Entertainment
- Bills & Utilities
- Healthcare
- Travel
- Income
- Transfer
- Other

Transaction: {description}
Amount: ${amount:.2f}

Respond with ONLY the category name, nothing else."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a financial assistant that categorizes transactions accurately."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=50
            )

            category = response.choices[0].message.content.strip()
            return category
        except Exception as e:
            print(f"Error categorizing transaction: {e}")
            return "Other"

    def categorize_batch(self, transactions: List[Dict]) -> List[str]:
        """
        Categorize multiple transactions at once for efficiency.
        """
        categories = []
        for txn in transactions:
            category = self.categorize_transaction(txn['description'], txn['amount'])
            categories.append(category)

        return categories

    def extract_transactions_from_text(self, text: str) -> List[Dict]:
        """
        Use LLM to extract transaction data from unstructured text (for PDFs).
        """
        prompt = f"""Extract all financial transactions from the following text.
For each transaction, extract:
- date (in YYYY-MM-DD format)
- description
- amount (as a number, negative for expenses, positive for income)

Return the result as a JSON array of objects with these fields.
If you cannot parse a date properly, use today's date.

Text:
{text[:3000]}  # Limit to avoid token limits

Respond with ONLY valid JSON, nothing else."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a financial data extraction assistant. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=2000
            )

            result = response.choices[0].message.content.strip()
            # Try to parse JSON, removing markdown code blocks if present
            if result.startswith("```"):
                result = result.split("```")[1]
                if result.startswith("json"):
                    result = result[4:]

            transactions = json.loads(result)
            return transactions
        except Exception as e:
            print(f"Error extracting transactions: {e}")
            return []
