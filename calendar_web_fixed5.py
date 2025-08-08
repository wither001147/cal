#!/usr/bin/env python3
from flask import Flask, request, redirect, url_for, render_template, flash
import json, os
from datetime import date, datetime
import calendar as calmod
from jinja2 import DictLoader

APP_TITLE = "Calendar Checklist"
DATA_PATH = os.environ.get("CAL_DATA", "calendar_data.json")

app = Flask(__name__)
app.secret_key = "dev-key"  # replace for production

# -------------------- Templates via DictLoader --------------------

TPL_BASE = r"""
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ title }}</title>
  <style>
    :root { --fg:#111; --bg:#fafafa; --muted:#666; --ok:#0a7; --err:#c33; --card:#fff; --border:#ddd; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; color: var(--fg); background: var(--bg); }
    header { padding: 12px 16px; background: var(--card); border-bottom: 1px solid var(--border); position: sticky; top: 0; }
    header a { text-decoration: none; color: inherit; }
    main { max-width: 1000px; margin: 20px auto; padding: 0 16px; }
    .row { display: flex; gap: 12px; flex-wrap: wrap; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 12px; }
    .muted { color: var(--muted); }
    .btn { display: inline-block; padding: 6px 10px; border: 1px solid var(--border); border-radius: 10px; text-decoration: none; background: #fff; cursor: pointer; }
    .btn:hover { filter: brightness(0.98); }
    .btn-danger { border-color: #f5b5b5; background: #ffe9e9; }
    .btn-ok { border-color: #b5e7d7; background: #e9fff8; }
    .grid-7 { display:grid; grid-template-columns: repeat(7,1fr); gap: 6px; align-items:start; grid-auto-rows: minmax(110px, auto); }
    .day { padding: 10px; border:1px solid var(--border); border-radius:10px; background:#fff; display:flex; flex-direction:column; gap:6px; }
    .day .n { font-weight: 700; }
    .day.mark { outline: 2px solid #8ad; }
    .flash { padding:10px; border-radius:10px; margin: 10px 0; }
    .flash.ok { background:#e9fff8; border:1px solid #b5e7d7; }
    .flash.err{ background:#ffe9e9; border:1px solid #f5b5b5; }
    .tag { display:inline-block; padding:0 6px; border-radius:999px; border:1px solid var(--border); margin-right:6px; font-size:11px; white-space:nowrap; }
    .mini { font-size: 13px; list-style: disc; list-style-position: inside; padding-left: 0; margin-left: 0; }
    .mini li { padding: 2px 0; }
    nav a { margin-right: 10px; }
    .cell-head { display:flex; justify-content:space-between; align-items:center; gap:8px; }
    .cell-head a { text-decoration:none; color: inherit; }
    .done { text-decoration: line-through; color: var(--muted); }
    .ellipsis { overflow-wrap: anywhere; }
  </style>
</head>
<body>
<header>
  <nav>
    <a href="{{ url_for('index') }}"><strong>{{ title }}</strong></a>
    <a href="{{ url_for('tags_view') }}">Tags</a>
  </nav>
</header>
<main>
  {% with messages = get_flashed_messages(with_categories=true) %}
    {% if messages %}
      {% for cat, msg in messages %}
        <div class="flash {{ 'ok' if cat=='ok' else 'err' }}">{{ msg }}</div>
      {% endfor %}
    {% endif %}
  {% endwith %}
  {% block content %}{% endblock %}
</main>
</body>
</html>
"""

TPL_MONTH = r"""
{% extends 'base.html' %}
{% block content %}
<h2>{{ month_name }} {{ y }}</h2>
<div class="row">
  <a class="btn" href="{{ url_for('month_view', year=prev_y, month=prev_m, tag=tag_filter) }}">&larr; Prev</a>
  <a class="btn" href="{{ url_for('month_view', year=next_y, month=next_m, tag=tag_filter) }}">Next &rarr;</a>
  <form method="get" action="{{ url_for('month_view') }}">
    <input type="hidden" name="year" value="{{ y }}">
    <input type="hidden" name="month" value="{{ m }}">
    <select name="tag" onchange="this.form.submit()">
      <option value="">-- filter by tag --</option>
      {% for t in tags %}
        <option value="{{ t }}" {% if t==tag_filter %}selected{% endif %}>#{{ t }}</option>
      {% endfor %}
    </select>
    {% if tag_filter %}<a class="btn" href="{{ url_for('month_view', year=y, month=m) }}">Clear</a>{% endif %}
  </form>
</div>
<br>
<div class="grid-7 card">
  {% for wd in ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'] %}
    <div class="muted"><strong>{{ wd }}</strong></div>
  {% endfor %}
  {% for week in weeks %}
    {% for day in week %}
      {% if day == 0 %}
        <div></div>
      {% else %}
        {% set dstr = y|string + '-' + '%02d' % m + '-' + '%02d' % day %}
        {% set entries = day_items.get(dstr, []) %}
        <div class="day {% if day in days_marked %}mark{% endif %}">
          <div class="cell-head">
            <a href="{{ url_for('day_view', dstr=dstr) }}"><div class="n">{{ day }}</div></a>
            {% if entries %}<div class="muted mini">{{ entries|length }} item{{ '' if entries|length==1 else 's' }}</div>{% endif %}
          </div>
          {% if entries %}
          <ul class="mini">
            {% for it in entries %}
              <li class="{{ 'done' if it.done else '' }} ellipsis">
                {{ it.text }}
                {% for t in (it.tags or [])|sort %}<span class="tag">#{{ t }}</span>{% endfor %}
              </li>
            {% endfor %}
          </ul>
          {% else %}
            <div class="muted mini">(no items)</div>
          {% endif %}
        </div>
      {% endif %}
    {% endfor %}
  {% endfor %}
</div>
{% endblock %}
"""

TPL_DAY = r"""
{% extends 'base.html' %}
{% block content %}
<h2>Day: {{ dstr }}</h2>

<div class="card">
  <h3>Add item</h3>
  <form method="post" action="{{ url_for('add_item') }}">
    <input type="hidden" name="date" value="{{ dstr }}">
    <input type="text" name="text" placeholder="What to do?" required size="40">
    <input type="text" name="tags" placeholder="comma,separated,tags">
    <button class="btn btn-ok" type="submit">Add</button>
  </form>
</div>

<div class="card">
  <h3>Items</h3>
  {% if not items %}
    <div class="muted">(no items)</div>
  {% else %}
    <ol class="list">
    {% for it in items %}
      {% set outer = loop %}
      <li>
        <form class="inline" method="post" action="{{ url_for('toggle_done') }}">
          <input type="hidden" name="date" value="{{ dstr }}">
          <input type="hidden" name="index" value="{{ outer.index0 }}">
          <button class="btn" type="submit">{% if it.done %}☑{% else %}☐{% endif %}</button>
        </form>
        <span class="{{ 'done' if it.done else '' }}">{{ it.text }}</span>
        {% for t in (it.tags or [])|sort %}
          <span class="tag">#{{ t }}
            <form class="inline" method="post" action="{{ url_for('unassign_tag') }}">
              <input type="hidden" name="date" value="{{ dstr }}">
              <input type="hidden" name="index" value="{{ outer.index0 }}">
              <input type="hidden" name="tag" value="{{ t }}">
              <button class="btn btn-danger" type="submit">x</button>
            </form>
          </span>
        {% endfor %}
        <form class="inline" method="post" action="{{ url_for('assign_tag') }}">
          <input type="hidden" name="date" value="{{ dstr }}">
          <input type="hidden" name="index" value="{{ outer.index0 }}">
          <input type="text" name="tag" placeholder="add tag" size="8">
          <button class="btn" type="submit">+</button>
        </form>
        <form class="inline" method="post" action="{{ url_for('delete_item') }}">
          <input type="hidden" name="date" value="{{ dstr }}">
          <input type="hidden" name="index" value="{{ outer.index0 }}">
          <button class="btn btn-danger" type="submit">Delete</button>
        </form>
      </li>
    {% endfor %}
    </ol>
  {% endif %}
</div>

<a class="btn" href="{{ url_for('month_view', year=dstr[:4], month=dstr[5:7]) }}">&larr; Back to month</a>
{% endblock %}
"""

TPL_TAGS = r"""
{% extends 'base.html' %}
{% block content %}
<h2>Tags</h2>
<div class="card">
  <h3>All tags</h3>
  {% if not tags %}
    <div class="muted">(no tags)</div>
  {% else %}
    {% for t in tags %}
      <form class="inline" method="post" action="{{ url_for('tag_del') }}">
        <span class="tag">#{{ t }}</span>
        <input type="hidden" name="tag" value="{{ t }}">
        <button class="btn btn-danger" type="submit">Delete</button>
      </form>
      <br>
    {% endfor %}
  {% endif %}
</div>

<div class="card">
  <h3>Add tag</h3>
  <form method="post" action="{{ url_for('tag_add') }}">
    <input type="text" name="tag" placeholder="new-tag" required>
    <button class="btn btn-ok" type="submit">Add</button>
  </form>
</div>
{% endblock %}
"""

# Register templates
app.jinja_loader = DictLoader({
    "base.html": TPL_BASE,
    "month.html": TPL_MONTH,
    "day.html": TPL_DAY,
    "tags.html": TPL_TAGS,
})

# -------------------- Data Layer --------------------

def load_db():
    if not os.path.exists(DATA_PATH):
        return {"tags": [], "items": {}}
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            data = {"tags": [], "items": {}}
    data.setdefault("tags", [])
    data.setdefault("items", {})
    return data

def save_db(data):
    tmp = DATA_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, DATA_PATH)

def ensure_date(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception:
        raise ValueError("Date must be YYYY-MM-DD")

# -------------------- Helpers --------------------

def items_on(db, dstr):
    return db["items"].get(dstr, [])

def month_days_with_items(db, y, m, tag_filter=None):
    days = set()
    prefix = f"{y:04d}-{m:02d}-"
    for dstr, items in db["items"].items():
        if not dstr.startswith(prefix):
            continue
        if tag_filter:
            include = any(tag_filter in (item.get("tags") or []) for item in items)
            if include:
                days.add(int(dstr[-2:]))
        else:
            days.add(int(dstr[-2:]))
    return days

def day_items_for_month(db, y, m, tag_filter=None):
    """Return dict of dstr -> items (optionally filtered by tag)."""
    prefix = f"{y:04d}-{m:02d}-"
    result = {}
    for dstr, items in db["items"].items():
        if not dstr.startswith(prefix):
            continue
        if tag_filter:
            filt = [it for it in items if tag_filter in (it.get("tags") or [])]
            if filt:
                result[dstr] = filt
        else:
            result[dstr] = items
    return result

# -------------------- Routes --------------------

@app.route("/")
def index():
    today = date.today()
    return redirect(url_for("month_view", year=today.year, month=today.month))

@app.route("/month")
def month_view():
    y = int(request.args.get("year", date.today().year))
    m = int(request.args.get("month", date.today().month))
    tag_filter = request.args.get("tag") or ""
    db = load_db()

    cal = calmod.Calendar(firstweekday=0)
    weeks = cal.monthdayscalendar(y, m)
    days_marked = month_days_with_items(db, y, m, tag_filter or None)
    day_items = day_items_for_month(db, y, m, tag_filter or None)

    def next_month(y, m):
        return (y+1, 1) if m == 12 else (y, m+1)

    def prev_month(y, m):
        return (y-1, 12) if m == 1 else (y, m-1)

    ny, nm = next_month(y, m)
    py, pm = prev_month(y, m)

    return render_template("month.html",
        title=APP_TITLE,
        y=y, m=m, month_name=calmod.month_name[m],
        weeks=weeks, days_marked=days_marked, day_items=day_items,
        tags=sorted(db["tags"]), tag_filter=tag_filter,
        next_y=ny, next_m=nm, prev_y=py, prev_m=pm
    )

@app.route("/day/<dstr>")
def day_view(dstr):
    d = ensure_date(dstr)
    db = load_db()
    items = items_on(db, dstr)
    return render_template("day.html",
        title=APP_TITLE, dstr=dstr, items=items, tags=sorted(db["tags"])
    )

# ----------- Item actions -----------

@app.post("/add_item")
def add_item():
    dstr = request.form["date"]
    text = request.form["text"].strip()
    tags = [t.strip() for t in request.form.get("tags","").split(",") if t.strip()]
    db = load_db()
    db["items"].setdefault(dstr, [])
    for t in tags:
        if t not in db["tags"]:
            db["tags"].append(t)
    db["items"][dstr].append({"text": text, "done": False, "tags": tags})
    save_db(db)
    flash("Added item.", "ok")
    return redirect(url_for("day_view", dstr=dstr))

@app.post("/toggle_done")
def toggle_done():
    dstr = request.form["date"]
    idx = int(request.form["index"])
    db = load_db()
    items = db["items"].get(dstr, [])
    if 0 <= idx < len(items):
        items[idx]["done"] = not items[idx].get("done", False)
        save_db(db)
        flash("Toggled.", "ok")
    else:
        flash("Invalid index.", "err")
    return redirect(url_for("day_view", dstr=dstr))

@app.post("/delete_item")
def delete_item():
    dstr = request.form["date"]
    idx = int(request.form["index"])
    db = load_db()
    items = db["items"].get(dstr, [])
    if 0 <= idx < len(items):
        items.pop(idx)
        if not items:
            db["items"].pop(dstr, None)
        save_db(db)
        flash("Deleted.", "ok")
    else:
        flash("Invalid index.", "err")
    return redirect(url_for("day_view", dstr=dstr))

@app.post("/assign_tag")
def assign_tag():
    dstr = request.form["date"]
    idx = int(request.form["index"])
    tag = request.form["tag"].strip()
    db = load_db()
    items = db["items"].get(dstr, [])
    if tag and 0 <= idx < len(items):
        if tag not in db["tags"]:
            db["tags"].append(tag)
        items[idx].setdefault("tags", [])
        if tag not in items[idx]["tags"]:
            items[idx]["tags"].append(tag)
        save_db(db)
        flash(f"Assigned tag #{tag}.", "ok")
    else:
        flash("Invalid index/tag.", "err")
    return redirect(url_for("day_view", dstr=dstr))

@app.post("/unassign_tag")
def unassign_tag():
    dstr = request.form["date"]
    idx = int(request.form["index"])
    tag = request.form["tag"].strip()
    db = load_db()
    items = db["items"].get(dstr, [])
    if 0 <= idx < len(items) and tag in (items[idx].get("tags") or []):
        items[idx]["tags"] = [t for t in items[idx]["tags"] if t != tag]
        save_db(db)
        flash(f"Removed tag #{tag}.", "ok")
    else:
        flash("Invalid index/tag.", "err")
    return redirect(url_for("day_view", dstr=dstr))

# ----------- Tag management -----------

@app.route("/tags")
def tags_view():
    db = load_db()
    return render_template("tags.html", title=APP_TITLE, tags=sorted(db["tags"]))

@app.post("/tag_add")
def tag_add():
    tag = request.form["tag"].strip()
    if not tag:
        flash("Empty tag.", "err")
        return redirect(url_for("tags_view"))
    db = load_db()
    if tag not in db["tags"]:
        db["tags"].append(tag)
        save_db(db)
        flash(f"Added tag #{tag}.", "ok")
    else:
        flash("Tag already exists.", "err")
    return redirect(url_for("tags_view"))

@app.post("/tag_del")
def tag_del():
    tag = request.form["tag"].strip()
    db = load_db()
    if tag in db["tags"]:
        db["tags"].remove(tag)
        for dstr, items in list(db["items"].items()):
            for it in items:
                if tag in (it.get("tags") or []):
                    it["tags"] = [t for t in it["tags"] if t != tag]
        save_db(db)
        flash(f"Deleted tag #{tag}.", "ok")
    else:
        flash("No such tag.", "err")
    return redirect(url_for("tags_view"))

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
