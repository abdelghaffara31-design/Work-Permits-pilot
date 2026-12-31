"""Token-based DOCX generation; separate files can be replaced without touching business rules."""
from io import BytesIO
from pathlib import Path
from copy import deepcopy
import re, zipfile
from docx import Document
from .domain import clean_persons,is_ns,is_renew,review,labor_result,ns_weight,label
BASE=Path(__file__).resolve().parent.parent/"master_forms"
PENDING={"72_nonshare_extract.docx","72_nonshare_renew.docx"}
def fmt(v):return "—" if v is None or v=="" else str(v)
def percent(v):return "—" if v is None else f"{v:.2f}%"
def terms(d):
    return {"3":"ثلاثة أشهر","6":"ستة أشهر","12":"عام واحد","36":"ثلاث سنوات"}.get(str(d.get("term")),"عام واحد")
def plan(d):
    ps=clean_persons(d);s=d["service"];law=d["law"]
    if is_ns(d):return [("72_nonshare_renew.docx" if is_renew(d) else "72_nonshare_extract.docx",ps)]
    if law=="159":
        if s=="renew":return [("159_renew_individual.docx",[p]) for p in ps]
        out=[]
        for sec,suffix in [("رقم صادر","issued"),("موافقة نهائية","final")]:
            members=[p for p in ps if p.get("security")==sec]
            if members:out.append((f"159_extract_{'group' if len(members)>1 else 'individual'}_{suffix}.docx",members))
        return out
    if s in ("recruit","recruit_fixed"):return [(f"72_{s}_{'group' if len(ps)>1 else 'individual'}.docx",ps)]
    if s=="proceed":return [(f"72_proceed_{'group' if len(ps)>1 else 'individual'}.docx",ps)]
    if s=="extend":return [("72_extend.docx",ps)]
    if s in ("extract","renew"):return [(f"72_{s}_{'group' if len(ps)>1 else 'individual'}.docx",ps)]
    return []
def context(d,ps,signer):
    c=d["company"];p=ps[0] if ps else {};lr=labor_result(d);w=ns_weight(d) if is_ns(d) else {}
    return dict(company=c["name"],shape=c["shape"],law=d["law"],company_address=c.get("address",""),activity=c.get("activity",""),request_no=d.get("request_no",""),request_date=d["request_date"],name=p.get("name",""),arabic_name=p.get("arabic_name") or p.get("name",""),nationality=p.get("nationality",""),job=p.get("job",""),passport=p.get("passport",""),passport_expiry=p.get("passport_expiry",""),previous_license=p.get("previous_license",""),previous_expiry=p.get("previous_expiry",""),security_date=p.get("security_date",""),security_ref=p.get("security_ref",""),security_status=p.get("security",""),term=terms(d),count=str(len(ps)),signer_name=signer,employee_name=d.get("employee_name",""),service=label(d),egy=fmt(d.get("egy")),foreign=fmt(d.get("foreign")),total_people=fmt(lr["total_people"]),egy_pay=fmt(d.get("egy_pay")),foreign_pay=fmt(d.get("foreign_pay")),total_pay=fmt(lr["total_pay"]),foreign_pct=percent(lr["foreign_pct"]),pay_pct=percent(lr["pay_pct"]),security_dates="، ".join(sorted(set(p.get("security_date") for p in ps if p.get("security_date")))) or "—",duration_start=d.get("duration_start",""),duration_end=d.get("duration_end",""),weight_total=fmt(w.get("total")),weight_capital=fmt(w.get("capital")),weight_workers=fmt(w.get("workers")),weight_activity=fmt(w.get("activity")),weight_location=fmt(w.get("location")),capital_egp=d.get("capital_egp",""),capital_usd=d.get("capital_usd",""),last_committee=d.get("last_committee",""),executive=d.get("executive",""),notes=d.get("notes",""))
TOKEN=re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
def replace_par(p,values):
    old=p.text
    if not TOKEN.search(old):return
    new=TOKEN.sub(lambda m:fmt(values[m.group(1)]) if m.group(1) in values else m.group(0),old)
    # Preserve the first run's paragraph/run formatting even if Word split a token.
    if p.runs:
        p.runs[0].text=new
        for r in p.runs[1:]:r.text=""
    else:p.add_run(new)
def all_pars(container):
    for p in container.paragraphs:yield p
    for t in container.tables:
        for row in t.rows:
            for cell in row.cells:yield from all_pars(cell)
def render_template(path,d,ps,signer=""):
    doc=Document(path);values=context(d,ps,signer)
    # A template row marked {{row_name}} can be repeated for every person.
    for t in doc.tables:
        for row in list(t.rows):
            if any("{{row_" in c.text for c in row.cells):
                parent=row._tr.getparent();pos=parent.index(row._tr)
                for i,p in enumerate(ps,1):
                    clone=deepcopy(row._tr);parent.insert(pos+i-1,clone)
                parent.remove(row._tr)
                # Identify repeated rows by token and fill in order, across tables.
                repeat=[r for r in t.rows if any("{{row_" in c.text for c in r.cells)]
                for i,(r,p) in enumerate(zip(repeat,ps),1):
                    rv={**values,"row_no":i,**{"row_"+k:v for k,v in p.items()}}
                    for c in r.cells:
                        for pp in all_pars(c):replace_par(pp,rv)
                break
    for p in all_pars(doc):replace_par(p,values)
    for sec in doc.sections:
        for c in (sec.header,sec.footer):
            for p in all_pars(c):replace_par(p,values)
    remaining=[p.text for p in all_pars(doc) if TOKEN.search(p.text)]
    if remaining:raise ValueError("يوجد حقل غير مربوط في القالب: "+remaining[0][:100])
    b=BytesIO();doc.save(b);return b.getvalue()
def bundle(d,signer="",base=BASE):
    errors,_=review(d)
    if errors:raise ValueError("لا يمكن تجهيز المستندات قبل استيفاء المراجعة.")
    entries=plan(d);missing=[n for n,_ in entries if not (Path(base)/n).is_file()]
    if not entries:raise ValueError("لا يوجد قالب لهذه الحالة.")
    if missing:raise FileNotFoundError("القالب غير متاح: "+", ".join(missing))
    out=BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for i,(name,ps) in enumerate(entries,1):
            z.writestr(f"{i:02d}_{name}",render_template(Path(base)/name,d,ps,signer))
    return out.getvalue()
