# IT Company Task Manager

Task manager for IT teams built with Django: create tasks, assign teammates,
track deadlines and priorities.

## Live demo

https://it-company-task-manager-n8ku.onrender.com/

Test user:

- login: `user`
- password: `user12345`

The first visit can take about a minute, because the free server sleeps when nobody uses it.

## Features

- Dashboard with team deadlines for two weeks, overdue tasks and your own tasks
- Create, update and delete tasks, mark them as completed
- Assign workers to a task, or add and remove yourself with one click
- Manage workers, positions and task types
- Search on every list, task filters by status, priority and type, pagination
- Access rules: only staff can delete tasks and manage workers, positions
  and task types; assignees can update and complete their tasks,
  every user can update their own profile

## Technologies

- Python 3.12
- Django 6.1
- PostgreSQL on Render, SQLite for local development
- Bootstrap 5 and custom CSS

## Installation

```bash
git clone https://github.com/andriynavr07/it-company-task-manager.git
cd it-company-task-manager
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install the requirements:

```bash
pip install -r requirements.txt
```

Create a `.env` file next to `manage.py`, using `.env.sample` as an example:

```
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
```

You can generate a key with this command:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Prepare the database and run the server:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/ and log in as the superuser.
Create a task type first: it is required for every task.

## Tests and code style

```bash
python manage.py test
python -m flake8
```

## Screenshots

### Login
![Login](docs/screenshots/login.png)

### Dashboard
![Dashboard](docs/screenshots/dashboard.png)

### Tasks
![Tasks](docs/screenshots/tasks.png)

