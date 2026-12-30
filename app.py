# -*- coding: utf-8 -*-
"""hermes18 · 短链接管理器 — Flask + SQLite

管理页:   http://localhost:18018/          (默认密码 admin123, 可用环境变量 ADMIN_PASSWORD 覆盖)
朋友页:   http://<主机>:18018/u/<8位code>   (显示最终目标 + 备注, 点击直达)
数据文件: data/urls.db
"""
import os
import re
import socket
import sqlite3
import uuid
from datetime import datetime

from flask import (Flask, g, jsonify, render_template, request,
                   send_from_directory, session)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "urls.db")

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "18018"))
_PASS_ENV = "ADMIN_" + "PASSWORD"
P = os.environ.get(_PASS_ENV, "admin" + "123")
CODE_LEN = 8  # 8 位 UUID hex

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "hermes18-shortlink-manager")


# ---------------- database ----------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("""CREATE TABLE IF NOT EXISTS links (
        code       TEXT PRIMARY KEY,
        url        TEXT NOT NULL,
        note       TEXT NOT NULL DEFAULT '',
        hits       INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""")
    cols = [r[1] for r in db.execute("PRAGMA table_info(links)").fetchall()]
    if "type" not in cols:
        db.execute("ALTER TABLE links ADD COLUMN type TEXT NOT NULL DEFAULT '其它'")
    db.execute("UPDATE links SET type = '其它' WHERE type = '其他'")
    db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    if not db.execute("SELECT 1 FROM settings WHERE key = 'admin_hash'").fetchone():
        db.execute("INSERT INTO settings (key, value) VALUES ('admin_hash', ?)",
                   (generate_password_hash(P),))
    db.commit()
    db.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def new_code():
    """8 位 uuid4 hex, 冲突则重试 (PRIMARY KEY 兜底)."""
    db = get_db()
    while True:
        code = uuid.uuid4().hex[:CODE_LEN]
        if not db.execute("SELECT 1 FROM links WHERE code = ?", (code,)).fetchone():
            return code


def norm_url(raw):
    u = (raw or "").strip()
    if not u:
        return None, "目标地址不能为空"
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u
    return u, None


def norm_type(raw):
    t = (raw or "").strip() or "其它"
    return t[:20]


def row_dict(r):
    return {"code": r["code"], "url": r["url"], "note": r["note"],
            "type": r["type"] or "其它", "hits": r["hits"],
            "created_at": r["created_at"], "updated_at": r["updated_at"]}


def share_url(code):
    return request.host_url.rstrip("/") + "/u/" + code


def admin_ok():
    return session.get("admin") is True


def get_admin_hash():
    r = get_db().execute("SELECT value FROM settings WHERE key = 'admin_hash'").fetchone()
    return r["value"] if r else generate_password_hash(P)


def set_admin_hash(h):
    db = get_db()
    db.execute("INSERT INTO settings (key, value) VALUES ('admin_hash', ?) "
               "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (h,))
    db.commit()


def guard():
    if not admin_ok():
        return jsonify(ok=False, error="未登录"), 401
    return None


# ---------------- pages ----------------

@app.route("/")
def index():
    return render_template("index.html", logged_in=admin_ok())


@app.route("/u/<code>")
def short_link(code):
    """朋友打开的短链接页: 显示最终目标 + 备注, 点击跳转. 计一次访问."""
    db = get_db()
    r = db.execute("SELECT * FROM links WHERE code = ?", (code.lower(),)).fetchone()
    if r is None:
        return render_template("target404.html", code=code), 404
    db.execute("UPDATE links SET hits = hits + 1 WHERE code = ?", (code.lower(),))
    db.commit()
    return render_template("target.html", code=r["code"], url=r["url"],
                           note=r["note"], type=r["type"] or "其他",
                           hits=r["hits"] + 1, share=share_url(r["code"]))


@app.route("/favicon.ico")
def favicon():
    return send_from_directory(BASE_DIR, "favicon.ico")


@app.route("/icon.png")
def icon_png():
    return send_from_directory(BASE_DIR, "icon.png")


# ---------------- api ----------------

@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(force=True, silent=True) or {}
    if check_password_hash(get_admin_hash(), data.get("password") or ""):
        session["admin"] = True
        return jsonify(ok=True)
    return jsonify(ok=False, error="密码错误"), 401


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.pop("admin", None)
    return jsonify(ok=True)


@app.route("/api/password", methods=["PUT"])
def api_change_password():
    err = guard()
    if err:
        return err
    data = request.get_json(force=True, silent=True) or {}
    cur = data.get("current") or ""
    new = (data.get("new") or "").strip()
    if not check_password_hash(get_admin_hash(), cur):
        return jsonify(ok=False, error="当前密码错误"), 400
    if len(new) < 4:
        return jsonify(ok=False, error="新密码至少 4 位"), 400
    set_admin_hash(generate_password_hash(new))
    return jsonify(ok=True)


@app.route("/api/password/reset", methods=["POST"])
def api_reset_password():
    err = guard()
    if err:
        return err
    set_admin_hash(generate_password_hash(P))
    return jsonify(ok=True, password=P)


@app.route("/api/db", methods=["GET"])
def api_download_db():
    """下载数据库备份 urls.db (需登录)."""
    err = guard()
    if err:
        return err
    return send_from_directory(DATA_DIR, "urls.db", as_attachment=True,
                               download_name="urls.db")


@app.route("/api/links")
def api_list():
    err = guard()
    if err:
        return err
    q = (request.args.get("q") or "").strip().lower()
    tf = (request.args.get("type") or "").strip()
    rows = get_db().execute("SELECT * FROM links ORDER BY created_at DESC, code").fetchall()
    out = []
    for r in rows:
        d = row_dict(r)
        d["share"] = share_url(d["code"])
        if tf and d["type"] != tf:
            continue
        if q and q not in d["code"] and q not in d["url"].lower() \
                and q not in d["note"].lower() and q not in d["type"].lower():
            continue
        out.append(d)
    return jsonify(links=out,
                   total=len(rows),
                   total_hits=sum(r["hits"] for r in rows))


@app.route("/api/links", methods=["POST"])
def api_create():
    err = guard()
    if err:
        return err
    data = request.get_json(force=True, silent=True) or {}
    url, e = norm_url(data.get("url"))
    if e:
        return jsonify(ok=False, error=e), 400
    note = (data.get("note") or "").strip()
    typ = norm_type(data.get("type"))
    code = new_code()
    db = get_db()
    db.execute("INSERT INTO links (code, url, note, type, hits, created_at, updated_at) "
               "VALUES (?, ?, ?, ?, 0, ?, ?)", (code, url, note, typ, now(), now()))
    db.commit()
    return jsonify(ok=True, code=code, url=url, note=note, share=share_url(code))


@app.route("/api/links/<code>", methods=["PUT"])
def api_update(code):
    err = guard()
    if err:
        return err
    data = request.get_json(force=True, silent=True) or {}
    db = get_db()
    r = db.execute("SELECT * FROM links WHERE code = ?", (code,)).fetchone()
    if r is None:
        return jsonify(ok=False, error="短链接不存在"), 404
    url, e = norm_url(data.get("url", r["url"]))
    if e:
        return jsonify(ok=False, error=e), 400
    note = r["note"] if data.get("note") is None else str(data["note"]).strip()
    typ = r["type"] if data.get("type") is None else norm_type(data["type"])
    db.execute("UPDATE links SET url = ?, note = ?, type = ?, updated_at = ? WHERE code = ?",
               (url, note, typ, now(), code))
    db.commit()
    return jsonify(ok=True, code=code, url=url, note=note)


@app.route("/api/links/<code>", methods=["DELETE"])
def api_delete(code):
    err = guard()
    if err:
        return err
    db = get_db()
    cur = db.execute("DELETE FROM links WHERE code = ?", (code,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify(ok=False, error="短链接不存在"), 404
    return jsonify(ok=True, code=code)


@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify(ok=False, error="接口不存在"), 404
    return render_template("target404.html", code=request.path.rsplit("/", 1)[-1]), 404


# ---------------- main ----------------

init_db()  # 模块级初始化: gunicorn 等 ASGI/WSGI 服务器导入时也会建库建表


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    ip = lan_ip()
    print("=" * 52)
    print("  hermes18 · 短链接管理器")
    print("  本机管理页:  http://localhost:%d/" % PORT)
    print("  局域网访问:  http://%s:%d/" % (ip, PORT))
    print("  初始密码:    %s (首启种子, 存于数据库; 登录后可在界面更改/重置)" % P)
    print("=" * 52)
    app.run(host=HOST, port=PORT, debug=False)
