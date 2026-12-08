
# Amul Parlour Pre-Order Desk

A web-based application for managing Amul parlour pre-orders, order status, and customer complaints.

## Features

- User authentication using JWT
- Role-based access for customers, parlour managers, and admins
- View and manage pre-orders
- Update order status
- Submit customer complaints
- Complaint categorization and priority detection
- Similar complaint search
- Admin web console

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- HTML, CSS, JavaScript
- JWT Authentication

## Project Setup

### 1. Clone the repository

```bash
git clone https://github.com/prashantkrhzb01-alt/capsttone_project.git
cd capsttone_project/server
```

### 2. Create and activate virtual environment

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Git Bash:

```bash
source .venv/Scripts/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the server folder.

Add your configuration:

```env
JWT_SECRET=replace_with_a_secure_secret_of_at_least_32_characters
DATABASE_URL=sqlite:///./app/desk.db
```

Never upload your real `.env` file or JWT secret to GitHub.

### 5. Seed the database

```bash
python -m app.seed seed_data
```

### 6. Run the application

```bash
python -m uvicorn app.main:app --reload
```

## Application URLs

- Admin Console: http://127.0.0.1:8000/console/
- Login Page: http://127.0.0.1:8000/login
- Swagger API Documentation: http://127.0.0.1:8000/docs

## Demo Accounts

All demo accounts use the password:

`Amul@2606`

| Role | Email |
|---|---|
| Admin | admin@desk.test |
| Manager | manager1@desk.test to manager6@desk.test |
| Customer | customer1@mail.test to customer40@mail.test |

## Run Tests

```bash
python -m pytest
```

## Manual Verification

1. Log in using a customer account.
2. Verify that the customer can view their orders.
3. Verify that the customer can submit a complaint.
4. Log in using a manager account.
5. Verify that the manager can view parlour orders.
6. Update an order status.
7. Verify that manager complaint tools are visible.
8. Log in using the admin account.
9. Verify admin access.

## Python Version

Check your Python version:

```bash
python --version
```

## Security Notes

- Keep `.env` private.
- Use a secure JWT secret.
- Do not commit database credentials or private secrets.
