"""Offline Santa Desk fixture and transaction boundary. Python standard library only."""
import argparse
import hashlib
import json
import sqlite3
import secrets
from pathlib import Path
from contextlib import closing

SCHEMA = """
CREATE TABLE run_id(token TEXT NOT NULL);
INSERT INTO run_id VALUES(hex(randomblob(16)));
CREATE TABLE greeting(booking_id TEXT PRIMARY KEY REFERENCES booking(id), theme TEXT,
 state TEXT, review TEXT UNIQUE, digest TEXT, deliveries INTEGER DEFAULT 0 CHECK(deliveries BETWEEN 0 AND 1));
CREATE TABLE slot(id TEXT PRIMARY KEY, label TEXT NOT NULL, capacity INTEGER NOT NULL,
                  open INTEGER NOT NULL CHECK(open IN (0,1)));
CREATE TABLE booking(id TEXT PRIMARY KEY, slot TEXT NOT NULL REFERENCES slot(id),
                     credit_cents INTEGER NOT NULL, payment_ref TEXT NOT NULL, revision INTEGER NOT NULL);
CREATE TABLE proposal(id TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL,
                      booking_id TEXT NOT NULL REFERENCES booking(id), target TEXT NOT NULL REFERENCES slot(id),
                      expected INTEGER NOT NULL, original TEXT NOT NULL, applied INTEGER);
CREATE TABLE outbox(proposal_id TEXT PRIMARY KEY REFERENCES proposal(id),
                    booking_id TEXT NOT NULL, slot TEXT NOT NULL, revision INTEGER NOT NULL);
INSERT INTO slot VALUES ('MON-1630','Mon Dec 14, 4:30 p.m. ET (past)',3,0),
 ('SAT-1615','Sat Dec 19, 4:15 p.m. ET',2,1),('SAT-1600','Sat Dec 19, 4:00 p.m. ET',1,1);
INSERT INTO booking VALUES ('SANTA-100','MON-1630',2500,'DEMO-PAY-100',1),
 ('SANTA-200','SAT-1600',1500,'DEMO-PAY-200',1);
"""

CLIP = Path(__file__).with_name("riley.wav")
EXPECTED = "29b3f0782ce8401178f100a39fe53ececae1bd59b3db94765cac498b8f3eb17e"

def check_audio():
    if not CLIP.is_file() or hashlib.sha256(CLIP.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError("Missing or changed demo greeting. Booking is safe.")


def one(db, sql, *args):
    return db.execute(sql, args).fetchone()


def booking(db, ident):
    row = one(db, """SELECT b.id,b.slot,s.label AS time,b.credit_cents,b.payment_ref,b.revision
                     FROM booking b JOIN slot s ON b.slot=s.id WHERE b.id=?""", ident)
    if not row:
        raise ValueError("Booking not found")
    return dict(row)


def available(db, target, ident):
    row = one(db, "SELECT label,capacity,open FROM slot WHERE id=?", target)
    used = one(db, "SELECT count(*) FROM booking WHERE slot=? AND id<>?", target, ident)[0]
    if not row or not row["open"] or used >= row["capacity"]:
        raise ValueError("Requested slot unavailable; booking unchanged")
    return row["label"]


def run(db, action, *args):
    if action in ("init","start"):
        setup = ("DELETE FROM booking WHERE id='SANTA-100'; UPDATE slot SET open=1,label='Mon Dec 14, 4:30 p.m. ET' WHERE id='MON-1630';"
                 if action=="start" else "INSERT INTO greeting(booking_id,theme,state) VALUES('SANTA-100','Christmas Eve','draft');")
        db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + setup + "\nCOMMIT;")
        return {"initialized": True, "sandbox": True}
    if action == "status":
        g=one(db,"SELECT * FROM greeting WHERE booking_id=?",args[0])
        return booking(db, args[0]) | {"greeting":dict(g) if g else None,"simulated_confirmations": one(
            db, "SELECT count(*) FROM outbox WHERE booking_id=?", args[0])[0]}
    with db:
        db.execute("BEGIN IMMEDIATE")
        if action=="book":
            if not one(db,"SELECT id FROM booking WHERE id='SANTA-100'"):
                available(db,"MON-1630","SANTA-100")
                db.execute("INSERT INTO booking VALUES ('SANTA-100','MON-1630',2500,'DEMO-PAY-100',1)")
                db.execute("INSERT INTO greeting(booking_id,theme,state) VALUES('SANTA-100','Christmas Eve','draft')")
            return run(db,"status","SANTA-100")
        if action=="later":
            booking(db,"SANTA-100")
            db.execute("UPDATE slot SET open=0,label='Mon Dec 14, 4:30 p.m. ET (past)' WHERE id='MON-1630'")
            return run(db,"status","SANTA-100")
        if action in ("prepare","release"):
            g=one(db,"SELECT * FROM greeting WHERE booking_id='SANTA-100'")
            if not g or g["theme"]!="Christmas Greetings":
                raise ValueError("No approved replacement")
            check_audio()
            if action=="prepare" and g["state"]=="queued":
                db.execute("UPDATE greeting SET state='review',review=?,digest=? WHERE booking_id='SANTA-100'",
                           ("PLAY-"+secrets.token_hex(6),EXPECTED))
            if action=="release":
                if not g["review"] or args[0]!=g["review"] or g["digest"]!=EXPECTED:
                    raise ValueError("Wrong audio approval")
                db.execute("UPDATE greeting SET state='delivered', deliveries=1 WHERE booking_id='SANTA-100' AND state='review'")
            return run(db,"status","SANTA-100")
        if action == "propose":
            request, ident, target = args
            current = booking(db, ident)
            if ident!="SANTA-100":
                raise ValueError("Only the fictional Riley request is supported")
            prior = one(db, "SELECT * FROM proposal WHERE request_id=?", request)
            if prior:
                if (prior["booking_id"], prior["target"]) != (ident, target):
                    raise ValueError("Request ID already used with different details")
                return dict(prior) | {"reused": True, "approval_required": prior["applied"] is None}
            if target == current["slot"]:
                raise ValueError("Booking already at requested time")
            label = available(db, target, ident)
            if one(db,"SELECT open FROM slot WHERE id='MON-1630'")[0]:
                raise ValueError("Advance the demo to later this week first")
            pid = "SD-" + hashlib.sha256(json.dumps(
                [request, ident, target, current["revision"],one(db,"SELECT token FROM run_id")[0],"Christmas Greetings"]).encode()).hexdigest()[:12]
            db.execute("INSERT INTO proposal VALUES (?,?,?,?,?,?,NULL)",
                       (pid, request, ident, target, current["revision"], current["slot"]))
            return {"id": pid, "before": current["time"], "after": label,
                    "credit_cents": current["credit_cents"], "due_cents":0,"replace":"Christmas Eve -> Christmas Greetings for Riley","approval_required": True}
        if action!="apply":
            raise ValueError("Unknown action")
        p = one(db, "SELECT * FROM proposal WHERE id=?", args[0])
        if not p:
            raise ValueError("Unknown proposal")
        if p["applied"] is not None:
            return {"status": "already_applied", "revision": p["applied"], "proposal": p["id"]}
        current = booking(db, p["booking_id"])
        if current["revision"] != p["expected"] or current["slot"] != p["original"]:
            raise ValueError("Booking changed since proposal; fresh approval required")
        available(db, p["target"], p["booking_id"])
        revision = current["revision"] + 1
        if db.execute("UPDATE greeting SET theme='Christmas Greetings',state='queued' WHERE booking_id=? AND state='draft' AND theme='Christmas Eve'",(p["booking_id"],)).rowcount!=1:
            raise ValueError("Greeting changed; stop")
        db.execute("UPDATE booking SET slot=?,revision=? WHERE id=?",
                   (p["target"], revision, p["booking_id"]))
        db.execute("INSERT INTO outbox VALUES (?,?,?,?)",
                   (p["id"], p["booking_id"], p["target"], revision))
        db.execute("UPDATE proposal SET applied=? WHERE id=?", (revision, p["id"]))
        return {"status": "moved", "proposal": p["id"], "revision": revision}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    for command, fields in {"init": [], "start":[], "book":[], "later":[], "prepare":[], "release":["review"], "propose": ["request", "booking", "target"],
                            "apply": ["proposal"], "status": ["booking"]}.items():
        p = sub.add_parser(command)
        for field in fields:
            p.add_argument(field)
        p.set_defaults(fields=fields)
    ns = parser.parse_args()
    try:
        with closing(sqlite3.connect(ns.db)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            print(json.dumps(run(db, ns.action, *(getattr(ns, f) for f in ns.fields))))
    except (sqlite3.Error, ValueError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
