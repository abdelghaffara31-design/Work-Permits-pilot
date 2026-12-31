"""Persistence adapters. The pilot uses a local SQLite database or a signed Apps Script gateway."""
from __future__ import annotations
import json, sqlite3, pathlib, hmac, hashlib, time, urllib.request, urllib.error
from copy import deepcopy
from contextlib import closing
from .domain import SCHEMA, uid, stamp, by_row, normalize_request, review, identity_key, stable
CHILDREN=("Request_Persons","Security_Status","Work_Permits","Deadlines")
class Conflict(RuntimeError):pass
class StorageError(RuntimeError):pass
def val(x): return "" if x is None else str(x)
def clean(table,row):return {k:val(row.get(k,"")) for k in SCHEMA[table]}
def find(rows,id):return next((r for r in rows if r["id"]==id),None)
def next_number(requests,year):
    prefix=f"WP-{year}-"
    nums=[int(r["request_no"][len(prefix):]) for r in requests if r["request_no"].startswith(prefix) and r["request_no"][len(prefix):].isdigit()]
    return prefix+str(max(nums,default=0)+1).zfill(5)
def prepare_changes(snapshot, payload):
    """Used in local adapter; mirror this contract in the remote gateway."""
    kind=payload["kind"];op=payload["op_id"];actor=payload["actor"];now=stamp()
    audit=find(snapshot["Audit_Log"],op)
    if audit:
        if kind=="request":return {},find(snapshot["Requests"],payload["request_id"])
        return {},{"ok":True}
    if kind=="user":
        u=clean("Users",payload["user"]);existing=next((r for r in snapshot["Users"] if r["username"].lower()==u["username"].lower()),None)
        if existing and existing["id"]!=u["id"]:raise Conflict("اسم المستخدم موجود بالفعل.")
        return {"Users":[u],"Audit_Log":[clean("Audit_Log",dict(id=op,employee_id=actor["id"],employee_name=actor["display_name"],action="user_upsert",timestamp=now,note=u["username"]))]}, {"ok":True}
    rid=payload["request_id"];current=find(snapshot["Requests"],rid);expected=int(payload["expected_revision"])
    if (int(current["revision"]) if current else 0)!=expected:raise Conflict("تم تعديل الطلب بواسطة موظف آخر. أعد فتح الطلب قبل الحفظ.")
    changes={t:[clean(t,r) for r in rs] for t,rs in payload["rows"].items() if t in SCHEMA and rs}
    for dl in changes.get("Deadlines",[]):
        if dl["stage"]=="2" and dl["cycle_id"] and any(x["cycle_id"]==dl["cycle_id"] and x["stage"]=="2" and x["is_active"]=="1" and x["request_id"]!=rid for x in snapshot["Deadlines"]):raise Conflict("سبق تسجيل مد مهلة لهذه الدورة.")
    # Do not let a draft or an identity variant overwrite a previously recorded passport identity.
    if "Foreigners" in changes:
        changes["Foreigners"]=[f for f in changes["Foreigners"] if not (find(snapshot["Foreigners"],f["id"]) and identity_key(find(snapshot["Foreigners"],f["id"]))!=identity_key(f))]
    r=changes["Requests"][0];r["revision"]=str(expected+1);r["request_no"]=current["request_no"] if current else next_number(snapshot["Requests"],r["request_date"][:4]);r["updated_at"]=now
    if current:r["created_at"]=current["created_at"];r["employee_id"]=current["employee_id"];r["employee_name"]=current["employee_name"]
    d=json.loads(r["payload_json"]);d.update(request_no=r["request_no"],revision=expected+1,created_at=r["created_at"],employee_id=r["employee_id"],employee_name=r["employee_name"]);r["payload_json"]=json.dumps(d,ensure_ascii=False,separators=(",",":"))
    for table in CHILDREN:
        new_ids={x["id"] for x in changes.get(table,[])}
        for old in snapshot[table]:
            if old["request_id"]==rid and old["id"] not in new_ids and old["is_active"]=="1":
                changes.setdefault(table,[]).append({**old,"is_active":"0"})
    changes["Audit_Log"]=[clean("Audit_Log",dict(id=op,request_id=rid,employee_id=actor["id"],employee_name=actor["display_name"],action="request_save",revision=expected+1,timestamp=now,note=r["status"]))]
    return changes,r

class SQLiteStore:
    def __init__(self,path):
        self.path=pathlib.Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db, db:
            for t,cols in SCHEMA.items():
                defs=",".join(f'"{c}" TEXT'+(" PRIMARY KEY" if c=="id" else " NOT NULL DEFAULT ''") for c in cols)
                db.execute(f'CREATE TABLE IF NOT EXISTS "{t}" ({defs})')
    def connect(self):
        db=sqlite3.connect(self.path,timeout=20,isolation_level="DEFERRED");db.row_factory=sqlite3.Row;db.execute("PRAGMA busy_timeout=20000");return db
    def snapshot(self,db=None):
        if db is None:
            with closing(self.connect()) as c:return self.snapshot(c)
        return {t:[dict(x) for x in db.execute(f'SELECT * FROM "{t}"')] for t in SCHEMA}
    def transact(self,payload):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changes,result=prepare_changes(self.snapshot(db),payload)
            for t,rows in changes.items():
                cols=SCHEMA[t]; quoted=",".join('"'+c+'"' for c in cols); placeholders=",".join("?" for c in cols)
                upd=",".join(f'"{c}"=excluded."{c}"' for c in cols if c!="id")
                db.executemany(f'INSERT INTO "{t}" ({quoted}) VALUES({placeholders}) ON CONFLICT(id) DO UPDATE SET {upd}',[[r.get(c,"") for c in cols] for r in rows])
            db.commit();return result
class SheetsStore:
    def __init__(self,url,secret,timeout=45):
        if not url.startswith("https://script.google.com/") or len(secret)<32:raise StorageError("اضبط رابط Apps Script ومفتاحًا عشوائيًا لا يقل عن 32 حرفًا.")
        self.url=url;self.secret=secret.encode();self.timeout=timeout
    def call(self,action,data=None):
        body=json.dumps(dict(action=action,timestamp=int(time.time()),nonce=uid(),data=data or {}),ensure_ascii=False,separators=(",",":"))
        sig=hmac.new(self.secret,body.encode(),hashlib.sha256).hexdigest()
        request=urllib.request.Request(self.url,data=json.dumps({"body":body,"signature":sig},ensure_ascii=False).encode(),headers={"Content-Type":"application/json"},method="POST")
        try:
            with urllib.request.urlopen(request,timeout=self.timeout) as r:result=json.loads(r.read().decode())
        except (OSError,ValueError,urllib.error.URLError) as e:raise StorageError("تعذر الوصول إلى قاعدة البيانات. عند الحفظ أعد المحاولة بنفس الطلب؛ قد تكون العملية تمت بالفعل.") from e
        if not result.get("ok"):
            if result.get("code")=="conflict":raise Conflict(result.get("message","تعارض في الحفظ."))
            raise StorageError(result.get("message","تعذر تنفيذ العملية."))
        return result["data"]
    def snapshot(self):return self.call("snapshot")
    def transact(self,payload):return self.call("commit",payload)
def save_request(repo,d,user,op_id=None):
    d=normalize_request(deepcopy(d))
    if d.get("status")!="مسودة":
        errors,_=review(d,repo.snapshot()["Foreigners"])
        if errors:raise StorageError("؛ ".join(errors))
    if d["law"]=="72" and d["service"]=="extend":
        previous=repo.snapshot()["Deadlines"]
        for p in d["people"]:
            if p.get("cycle_id") or p.get("first_start"):continue
            fid=stable("foreigner",p.get("nationality"),p.get("passport"))
            matching=[r for r in previous if r["company_id"]==d["company"]["id"] and r["foreigner_id"]==fid and r["stage"]=="1" and r["is_active"]=="1"]
            if matching:p["cycle_id"]=matching[-1]["cycle_id"]
    rows=by_row(d,user)
    p=dict(kind="request",op_id=op_id or uid(),request_id=d["id"],expected_revision=d["revision"],actor={"id":user["id"],"display_name":user["display_name"]},rows=rows)
    result=repo.transact(p)
    return json.loads(result["payload_json"])
def save_user(repo,user,actor,op=None):
    return repo.transact(dict(kind="user",op_id=op or uid(),actor={"id":actor["id"],"display_name":actor["display_name"]},user=user))
