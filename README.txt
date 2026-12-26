FIXED AI TEST CASE GENERATOR

Fixes included:
- One consistent SQLite table name: test_cases
- project.db is created automatically
- Missing users columns are added automatically
- uploads.created_at is added automatically
- test_cases.created_at/updated_at are added automatically
- Dashboard count query is fixed
- Register/login use the same database
- Profile age/gender/address are supported

Run:
1. Activate your venv.
2. pip install -r requirements.txt
3. Set OPENAI_API_KEY if you want AI generation.
4. python app.py
5. Open http://127.0.0.1:5000

If your old project.db is badly mismatched, BACK IT UP and delete it once.
The app will recreate a clean project.db automatically.
