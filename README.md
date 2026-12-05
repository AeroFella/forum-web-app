# forum-web-app
Secure Application Programming

Main branch/version of my simple forum web application for
Secure Application Programming module
Change branches by running
git checkout branchname
replace branchname with main, secure or insecure
Database is auto created on first time running the web app

To get it fully working you must
1. clone project from github
2. create virtual environment -> python -m venv .venv -> .venv\scripts\activate
3. pip install -r requirements.txt
4. uvicorn app.main:app --reload

To run the playwright test in secure branch only
1. .venv\scripts\activate
2. pytest test_app.py -v

Admin roles can be assigned by the following command
python make_admin.py username
