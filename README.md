# Retail Shop Billing System

A billing application for a small retail shop, built with a Python backend
and HTML/CSS/JavaScript frontend. Only Python 3 built-in modules are used,
so no `pip install` is needed.

**Tech Stack:** Python, SQLite, datetime, File Handling, HTML, CSS,
JavaScript, PDF generation (built with Python only)

## How to run on Mac (easiest: single file)

1. Open Terminal (or VS Code Terminal).
2. Type `python3 ` with a space after it.
3. Drag `retail_billing.py` from Finder into the Terminal window.
4. Press Enter. Your browser opens automatically at http://localhost:8003

Do **not** use VS Code Live Server (Go Live / port 5500) — it cannot run Python.

Folder version: run `python3 app.py` inside this folder.

## Features

- **New Bill page:** Click products to add them, change quantities with + / −,
  enter customer name, phone, payment method, discount % and GST %.
  Subtotal, discount, GST and final payable amount calculate automatically.
- **Products page:** Add/edit/delete products with category, price and stock.
  Stock reduces automatically when a bill is generated; billing more than
  the available stock is blocked.
- **Old Bills page:** Every bill is saved in SQLite (`shop.db`) with bill
  number (e.g. INV-20261222-0001) and date. Search by bill number,
  customer name, or phone when a customer asks for a copy.
- **Print / share:** Print the formatted bill, or download it as a
  **PDF** or text file.
- **Dashboard:** Today's sales, bills today, this month's sales,
  top selling products, and low-stock warnings.
- 10 sample shop products are added automatically on first run.
