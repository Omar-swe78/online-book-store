## Leaf & Lines — Online Book Store

A minimalist online bookstore built with Python (Flask) plus vanilla HTML/CSS. Browse a curated catalog, read book details, and keep a simple session cart.

### Features

- Filter/search catalog by title, author, or tag
- Detailed product pages with inventory and rating info
- Session-backed cart with add/remove actions
- Responsive layout using plain CSS (no frameworks)
- Email-based signup/login with hashed passwords and session auth

### Stack

- Python 3.11+
- Flask 3.x
- HTML templates (Jinja2)
- Vanilla CSS

### Setup

```bash
python -m venv .venv
.venv\Scripts\activate             # Windows PowerShell
pip install -r requirements.txt
python app.py
```

Visit `http://127.0.0.1:5000` to explore the storefront. Cart and auth state live in the Flask session, so they clear when the server restarts. User records are stored in `data/users.json`; delete the file to reset accounts.

### Customization Ideas

- Swap `data/books.json` with your own catalog or hook up a database
- Replace the JSON auth store with SQLite/Postgres and add password reset flows
- Add authentication and checkout integrations
- Write Cypress/Playwright smoke tests for UI workflows
- Deploy via Render, Railway, or Azure App Service for a live demo

