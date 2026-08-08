# Secure Login System

A secure web-based authentication system that protects user accounts using password authentication and Two-Factor Authentication (2FA).

## Features

* User Registration and Login
* Password Authentication
* Two-Factor Authentication (2FA)
* Secure User Dashboard
* SQLite Database
* Session-Based Authentication

## Technologies

**Backend:** Python, Flask, SQLite
**Frontend:** HTML, CSS, JavaScript

## Project Structure

```text
secure-login-system/
├── backend/
│   ├── app.py
│   └── requirements.txt
└── frontend/
    ├── index.html
    ├── register.html
    ├── dashboard.html
    ├── setup_2fa.html
    ├── verify_2fa.html
    ├── main.js
    └── style.css
```

## Run Locally

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open `frontend/index.html` in your browser.
