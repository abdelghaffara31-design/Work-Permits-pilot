from __future__ import annotations
import os, time, datetime as dt, json
from pathlib import Path
from io import BytesIO
import streamlit as st
from gafi import __version__
from gafi.domain import *
from gafi.storage import SQLiteStore,SheetsStore,save_request,save_user,Conflict,StorageError
from gafi.auth import hash_password,verify_password
from gafi.excel import template,read_workers
from gafi.templates import BASE,plan,bundle

st.set_page_config(page_title="تراخيص عمل الأجانب",page_icon="📄",layout="wide",initial_sidebar_state="expanded")
st.markdown("""<style>
/* Dark dashboard — all functional widgets remain native Streamlit controls. */
:root {
  color-scheme: dark;
  --gafi-bg:#0b1323; --gafi-side:#0e1b2f; --gafi-panel:#142238;
  --gafi-input:#101d30; --gafi-border:#30435c; --gafi-text:#eef4fb;
  --gafi-muted:#b1c1d4; --gafi-teal:#51d8c9; --gafi-primary:#147d73;
}
html,body,[data-testid="stAppViewContainer"],[data-testid="stSidebar"]{
  direction:rtl;text-align:right;font-family:"Segoe UI",Tahoma,Arial,sans-serif;
}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{
  background:var(--gafi-bg)!important;color:var(--gafi-text)!important;
}
[data-testid="stHeader"]{background:var(--gafi-bg)!important;border-bottom:1px solid #182b42;}
[data-testid="stToolbar"],[data-testid="stToolbar"] button,[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapsedControl"] button{color:var(--gafi-text)!important;}
[data-testid="stMainBlockContainer"],.block-container{max-width:1440px;padding-top:2.3rem;padding-bottom:3rem;}
[data-testid="stSidebar"]{
  background:var(--gafi-side)!important;color:var(--gafi-text)!important;
  border-inline-end:1px solid var(--gafi-border);
}
[data-testid="stSidebarContent"]{background:var(--gafi-side)!important;}
[data-testid="stSidebarUserContent"]{padding:1.5rem 1.1rem!important;}
[data-testid="stMarkdownContainer"],[data-testid="stWidgetLabel"],[data-testid="stMetricLabel"]{
  direction:rtl;text-align:right;color:var(--gafi-text)!important;
}
[data-testid="stMarkdownContainer"] p,[data-testid="stWidgetLabel"] p,
[data-testid="stMetricLabel"] p,[data-testid="stRadio"] label,
[data-testid="stCheckbox"] label,[data-testid="stExpander"] summary{
  color:var(--gafi-text)!important;
}
h1,h2,h3,h4{font-family:"Segoe UI",Tahoma,Arial,sans-serif!important;
  letter-spacing:0!important;color:#f3f7fc!important;line-height:1.45!important;}
h1{font-size:clamp(1.65rem,2.9vw,2.4rem)!important;font-weight:750!important;}
h2{font-size:1.36rem!important;} h3{font-size:1.13rem!important;}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p,
[data-testid="stCaptionContainer"] [data-testid="stMarkdownContainer"] p{
  color:var(--gafi-muted)!important;opacity:1!important;font-size:.86rem!important;
}
[data-testid="stWidgetLabel"] p{font-size:.94rem!important;font-weight:600!important;}
/* Panels and dashboard cards */
[data-testid="stVerticalBlockBorderWrapper"]{border-color:var(--gafi-border)!important;border-radius:14px;}
[data-testid="stForm"],[data-testid="stExpander"] details{
  background:var(--gafi-panel)!important;border:1px solid var(--gafi-border)!important;border-radius:13px!important;
}
[data-testid="stForm"]{padding:1.35rem!important;}
[data-testid="stExpander"] summary:hover{background:#1a304a!important;}
[data-testid="stMetric"]{
  background:linear-gradient(155deg,#172740,#121f34)!important;
  border:1px solid #344b66;border-top:3px solid #2fb5aa;border-radius:14px;
  padding:17px 19px;min-height:112px;
}
[data-testid="stMetricLabel"] p{color:var(--gafi-muted)!important;font-weight:600!important;}
[data-testid="stMetricValue"]{color:#f3f8ff!important;direction:ltr;text-align:right;font-weight:750!important;font-size:1.9rem!important;}
[data-testid="stMetricValue"]>div{color:#f3f8ff!important;}
/* Buttons: white on deep teal, pale text on slate. */
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"] button{
  min-height:42px;border-radius:9px!important;font-weight:650!important;
  color:var(--gafi-text)!important;background:#1c2e46!important;
  border:1px solid #36516f!important;transition:background .15s,border-color .15s;
}
.stButton>button p,.stDownloadButton>button p,[data-testid="stFormSubmitButton"] button p{color:inherit!important;}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stFormSubmitButton"] button:hover{
  background:#25415c!important;border-color:#67c8bf!important;color:#ffffff!important;
}
button[data-testid="stBaseButton-primary"],button[kind="primary"],
[data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-primaryFormSubmit"]{
  background:#147d73!important;border:1px solid #21988c!important;color:#fff!important;
}
button[data-testid="stBaseButton-primary"]:hover,button[kind="primary"]:hover,
[data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-primaryFormSubmit"]:hover{
  background:#11675f!important;color:#fff!important;border-color:#5bd7c7!important;
}
button:disabled{opacity:.56!important;cursor:not-allowed;}
button:focus-visible,input:focus-visible,textarea:focus-visible,[role="combobox"]:focus-visible{
  outline:2px solid var(--gafi-teal)!important;outline-offset:2px;
}
[data-testid="stSidebar"] [data-testid="stButton"]>button{min-height:43px;justify-content:flex-start;padding-inline:14px;}
[data-testid="stSidebar"] [data-testid="stButton"]>button[data-testid="stBaseButton-secondary"]{
  background:transparent!important;border-color:transparent!important;
}
[data-testid="stSidebar"] [data-testid="stButton"]>button[data-testid="stBaseButton-secondary"]:hover{
  background:#203651!important;border-color:#36516f!important;
}
/* Native RTL controls need space between the marker and its label. */
[data-testid="stCheckbox"] label,[data-testid="stRadio"] label{
  gap:.7rem!important;column-gap:.7rem!important;align-items:center!important;
}
[data-testid="stCheckbox"] label>div:last-child,[data-testid="stRadio"] label>div:last-child{
  margin-inline-start:.18rem!important;
}
/* Inputs, labels, dropdowns, calendar and uploaders. */
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,[data-testid="stDateInput"] input{
  text-align:right;direction:rtl;color:var(--gafi-text)!important;caret-color:var(--gafi-teal);
}
[data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="textarea"],
[data-baseweb="select"]>div{
  background:var(--gafi-input)!important;border-color:var(--gafi-border)!important;
  color:var(--gafi-text)!important;border-radius:9px!important;
}
[data-baseweb="input"] input,[data-baseweb="textarea"] textarea,
[data-baseweb="select"] input,[data-baseweb="select"] span,[data-baseweb="select"] div{
  color:var(--gafi-text)!important;
}
[data-baseweb="select"] svg,[data-baseweb="input"] svg{color:var(--gafi-muted)!important;}
input::placeholder,textarea::placeholder{color:#a2b3c7!important;opacity:1!important;}
[data-baseweb="input"]:focus-within,[data-baseweb="textarea"]:focus-within,
[data-baseweb="select"]>div:focus-within{border-color:var(--gafi-teal)!important;box-shadow:0 0 0 1px #51d8c9!important;}
[data-baseweb="popover"],[data-baseweb="menu"],[data-baseweb="calendar"],[role="listbox"]{
  background:#172940!important;color:var(--gafi-text)!important;direction:rtl;
}
[data-baseweb="popover"] [role="option"],[data-baseweb="menu"] li{color:var(--gafi-text)!important;}
[data-baseweb="popover"] [role="option"]:hover,[data-baseweb="menu"] li:hover{background:#25415c!important;}
[data-testid="stFileUploaderDropzone"]{background:var(--gafi-input)!important;border:1px dashed #4b6a88;border-radius:12px;}
[data-testid="stFileUploaderDropzone"] small,[data-testid="stFileUploaderDropzone"] span{color:var(--gafi-muted)!important;}
[data-testid="stFileUploaderDropzone"] button{background:#1c2e46!important;color:var(--gafi-text)!important;border-color:#36516f!important;}
[data-testid="stProgress"] p{color:var(--gafi-text)!important;font-weight:650;}
[data-testid="stProgress"] [role="progressbar"]{background:#293c54!important;}
[data-testid="stProgress"] [role="progressbar"]>div{background:#28b4a6!important;}
/* Status messages stay legible under either saved browser theme. */
[data-testid="stAlertContainer"]{border-radius:10px!important;border:1px solid #39526e;}
[data-testid="stAlertContainer"] [data-testid="stMarkdownContainer"] p{color:inherit!important;opacity:1!important;}
[data-testid="stAlertContainer"][kind="info"],[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]){background:#152d48!important;color:#dbeeff!important;}
[data-testid="stAlertContainer"][kind="success"],[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]){background:#123c35!important;color:#ccf5e5!important;}
[data-testid="stAlertContainer"][kind="warning"],[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]){background:#44351d!important;color:#ffebbd!important;}
[data-testid="stAlertContainer"][kind="error"],[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]){background:#452536!important;color:#ffdae0!important;}
[data-testid="stAlertContainer"] svg{color:inherit!important;}
[data-testid="stDataFrame"]{border:1px solid var(--gafi-border);border-radius:10px;overflow:hidden;}
hr{border-color:var(--gafi-border)!important;}
a{color:#69dfd0!important;}
@media(max-width:700px){
  [data-testid="stMainBlockContainer"],.block-container{padding-inline:1rem;padding-top:1.5rem;}
  [data-testid="stMetric"]{min-height:90px;padding:12px;}
}
</style>""",unsafe_allow_html=True)

# Streamlit emits a visible missing-secrets warning even when caught; avoid reading
# secrets in a normal, unconfigured local demo.
secret_paths=[Path(p).expanduser() for p in st.get_option("secrets.files")]
try: cfg=dict(st.secrets.get("app",{})) if any(p.exists() for p in secret_paths) else {}
except Exception:cfg={}
mode=str(cfg.get("mode",os.environ.get("GAFI_MODE","demo"))).lower()
if mode not in ("demo","google"):st.error("وضع التشغيل غير صحيح: demo أو google.");st.stop()
# Create a lightweight adapter directly; avoid cached-source inspection during Cloud reloads.
def make_store(mode,url,secret):
    return SheetsStore(url,secret) if mode=="google" else SQLiteStore(Path(__file__).parent/".local"/"pilot.sqlite3")
try: repo=make_store(mode,cfg.get("gateway_url",""),cfg.get("gateway_secret",""))
except StorageError as e:st.error(str(e));st.stop()
ss=st.session_state
def data(force=False):
    if force or "cached_data" not in ss or time.time()-ss.get("cache_time",0)>12:
        ss.cached_data=repo.snapshot();ss.cache_time=time.time()
    return ss.cached_data
def invalidate():ss.pop("cached_data",None);ss.pop("cache_time",None)
def bootstrap():
    snap=data()
    if snap["Users"]:return
    if mode=="google":
        h=str(cfg.get("admin_password_hash",""))
        if not h.startswith("pbkdf2_sha256$"):raise StorageError("اضبط admin_password_hash في الإعدادات لأول تشغيل.")
        uname=str(cfg.get("admin_username","admin"));name=str(cfg.get("admin_name","مدير النظام"))
    else:uname="admin";name="مدير تجريبي";h=hash_password("Demo-2027!")
    admin=dict(id=stable("user",uname),username=uname,display_name=name,role="admin",password_hash=h,active="1",updated_at=stamp())
    try:save_user(repo,admin,admin)
    except Conflict:pass
    invalidate()
try:bootstrap()
except Exception as e:st.error("تعذر تهيئة قاعدة البيانات: "+str(e));st.stop()
def logout():
    for k in list(ss.keys()):del ss[k]
    st.rerun()
def login():
    st.title("نظام إدارة تراخيص عمل الأجانب")
    st.caption("نسخة اختبار ومراجعة — "+__version__)
    if mode=="demo":st.info("قاعدة محلية تجريبية فقط. اسم المستخدم: admin — كلمة المرور: Demo-2027!")
    if time.time()<ss.get("login_block_until",0):st.warning("محاولات كثيرة؛ انتظر دقيقة ثم أعد المحاولة.");return
    a,b,c=st.columns([1,2,1])
    with b:
        with st.form("login"):
            username=st.text_input("اسم المستخدم")
            password=st.text_input("كلمة المرور",type="password")
            ok=st.form_submit_button("تسجيل الدخول",type="primary",use_container_width=True)
        if ok:
            try:u=next((u for u in data(True)["Users"] if u["username"].lower()==username.strip().lower() and u["active"]=="1"),None)
            except Exception:st.error("تعذر الوصول للقاعدة.");return
            if u and verify_password(password,u["password_hash"]):
                ss.user={k:u[k] for k in ("id","username","display_name","role")};ss.page="home";ss.epoch=0;ss.login_attempts=0;st.rerun()
            else:
                ss.login_attempts=ss.get("login_attempts",0)+1
                if ss.login_attempts>=5:ss.login_block_until=time.time()+60;ss.login_attempts=0
                st.error("اسم المستخدم أو كلمة المرور غير صحيح.")
if "user" not in ss:login();st.stop()
user=ss.user
try:
    current=next((u for u in data()["Users"] if u["id"]==user["id"] and u["active"]=="1"),None)
    if not current:logout()
except Exception as e:st.error("تعذر الوصول لقاعدة البيانات: "+str(e));st.stop()
user["role"]=current["role"]
user["display_name"]=current["display_name"]
def go(page):ss.page=page;st.rerun()
def new(d=None):
    ss.draft=d or new_request(user);ss.epoch=ss.get("epoch",0)+1;ss.step=0;ss.pop("pending_save",None);ss.pop("company_restored",None);ss.page="new";st.rerun()
def load_request(row):new(hydrate_request(json.loads(row["payload_json"]),user))
def k(name):return f"v{ss.epoch}_{name}"
def text(obj,field,caption,prefix="",help=None):
    obj[field]=st.text_input(caption,value=str(obj.get(field,"") or ""),key=k(prefix+field),help=help);return obj[field]
def select(obj,field,caption,options,prefix="",display=None,help=None):
    val=obj.get(field,"");options=list(options)
    if val not in options:val=options[0]
    obj[field]=st.selectbox(caption,options,index=options.index(val),key=k(prefix+field),format_func=display or (lambda x:x or "اختر"),help=help)
    return obj[field]
def dt_field(obj,field,caption,prefix=""):
    v=st.date_input(caption,value=date(obj.get(field)),key=k(prefix+field),format="DD/MM/YYYY")
    obj[field]=v.isoformat() if v else "";return obj[field]
def yn(obj,field,caption,prefix=""):return select(obj,field,caption,YESNO,prefix)
def message(s):ss.flash=s
def save(d,status=None):
    if not d["company"].get("name","").strip():st.warning("سجل اسم الشركة قبل حفظ الطلب.");return False
    if not date(d.get("request_date")):st.error("تاريخ الطلب غير صحيح.");return False
    target=status or d.get("status","مسودة")
    if target!="مسودة":
        errs,_=review(d,data(True)["Foreigners"])
        if errs:
            for e in errs:st.error(e)
            return False
    if status:d["status"]=status
    # Reuse the SAME operation identifier in case of timeout; server commits idempotently.
    pending=ss.get("pending_save")
    if not pending or pending["id"]!=d["id"]:
        pending={"id":d["id"],"op":uid(),"payload":json.dumps(d,ensure_ascii=False,sort_keys=True)};ss.pending_save=pending
    elif pending["payload"]!=json.dumps(d,ensure_ascii=False,sort_keys=True):
        st.error("نتيجة الحفظ السابق غير مؤكدة. أعد فتح الطلب من الأرشيف قبل تغيير بياناته أو أعد نفس عملية الحفظ.");return False
    try:
        result=save_request(repo,d,user,pending["op"]);ss.draft=result;ss.pop("pending_save",None);invalidate();message("تم الحفظ بنجاح: "+result["request_no"]);return True
    except Conflict as e:st.error(str(e));ss.pop("pending_save",None);return False
    except Exception as e:st.error(str(e));return False
def show_rows(rows):
    if not rows:st.info("لا توجد طلبات.");return
    st.dataframe([{"رقم الطلب":r["request_no"],"الشركة":r["company_name"],"القانون":r["law"],"الخدمة":SERVICES.get(r["law"],{}).get(r["service"],r["service"]),"الحالة":r["status"],"الموظف":r["employee_name"],"التاريخ":r["request_date"]} for r in rows],use_container_width=True,hide_index=True)
def records_page(only_drafts=False):
    st.title("استكمال طلب سابق" if only_drafts else "البحث والأرشيف")
    q=st.text_input("البحث باسم الشركة أو رقم الطلب أو اسم الأجنبي أو رقم جواز السفر")
    if st.button("تحديث القائمة"):invalidate();st.rerun()
    snap=data(); rows=[r for r in snap["Requests"] if not only_drafts or r["status"]=="مسودة"]
    if q.strip():
        query=norm(q);person_ids={p["request_id"] for p in snap["Request_Persons"] if p["is_active"]=="1" and query in norm(p["name"]+" "+p["passport"])}
        rows=[r for r in rows if query in norm(r["company_name"]+" "+r["request_no"]) or r["id"] in person_ids]
    rows.sort(key=lambda r:r["updated_at"],reverse=True);show_rows(rows)
    if rows:
        sel=st.selectbox("اختر الطلب",rows,format_func=lambda r:f'{r["request_no"]} — {r["company_name"]}')
        if st.button("فتح الطلب",type="primary"):load_request(sel)
def home():
    st.title("أهلًا بك، "+user["display_name"])
    st.caption("إدارة الطلب، متابعة إجراءات الأجانب، وتجهيز الخطابات من القوالب.")
    r=data()["Requests"]
    a,b,c=st.columns(3)
    a.metric("إجمالي الطلبات",len(r));b.metric("مسودات",sum(x["status"]=="مسودة" for x in r));c.metric("تم إعداد المستندات",sum(x["status"]=="تم إعداد المستندات" for x in r))
    with st.container(border=True):
        a,b,c=st.columns(3)
        if a.button("＋ تسجيل طلب جديد",type="primary",use_container_width=True):new()
        if b.button("استكمال طلب سابق",use_container_width=True):go("continue")
        if c.button("متابعة المهل",use_container_width=True):go("deadlines")
    st.subheader("آخر الطلبات")
    show_rows(sorted(r,key=lambda x:x["updated_at"],reverse=True)[:10])
def screen_service(d):
    st.subheader("القانون والخدمة")
    law=st.radio("اختر القانون",["159","72"],index=["159","72"].index(d["law"]),format_func=lambda x:"قانون 159 لسنة 1981" if x=="159" else "قانون الاستثمار (72 / 8)",horizontal=True,key=k("law"))
    if law!=d["law"]:
        d["law"]=law;d["service"]=next(iter(SERVICES[law]));d["company"]["id"]="";d["company"]["shape"]="";d["term"]="12"
        for p in d["people"]:p["job"]=""
    options=list(SERVICES[law]);s=st.radio("الخدمة المطلوبة",options,index=options.index(d["service"]) if d["service"] in options else 0,format_func=lambda x:SERVICES[law][x],key=k("service_"+law))
    if s!=d["service"]:
        d["service"]=s;d["term"]="6" if s=="proceed" or s=="extend" else "12"
        if not requires_address(d):d["company"]["address"]=""
        if not is_ns(d):d["company"]["activity"]=""
    if is_ns(d):st.warning("متاح تسجيل ومراجعة الطلب وحساب الوزن النسبي. إصدار الخطاب ينتظر القالب الرسمي.")
def screen_company(d):
    c=d["company"];st.subheader("بيانات الشركة والطلب")
    existing=[r for r in data()["Companies"] if r["law"]==d["law"]]
    if existing:
        row=st.selectbox("استرجاع شركة مسجلة (اختياري)",[None]+existing,format_func=lambda r:r["name"] if r else "شركة جديدة",key=k("company_lookup"))
        if row and st.button("استرجاع بيانات الشركة",key=k("lookup_btn")):
            source=restore_company(d,row,data(True)["Requests"])
            ss.company_restored=source or "بيانات الشركة الأساسية"
            ss.epoch+=1;st.rerun()
    if ss.get("company_restored"):st.success("تم الاسترجاع؛ مصدر آخر كشف: "+ss.pop("company_restored")+" — راجع القيم المسترجعة قبل الحفظ.")
    old=c.get("name","")
    text(c,"name","اسم الشركة")
    if norm(old)!=norm(c["name"]) and old:c["id"]=""
    a,b=st.columns(2)
    with a:dt_field(d,"request_date","تاريخ تقديم الطلب")
    with b:
        prev=c.get("shape");select(c,"shape","الشكل القانوني",[""]+list(SHAPES_159 if d["law"]=="159" else SHAPES_72),prefix="company_"+d["law"]+"_")
        if prev!=c["shape"] and (d["law"]=="159" or is_ns(d)):
            for p in d["people"]:
                if p.get("job") not in roles(d):p["job"]=""
    if d["law"]=="159" and c["shape"]=="شخص واحد":select(c,"owner_type","نوع مالك الشركة",["","طبيعي","اعتباري"])
    if d["law"]=="159":dt_field(c,"founded","تاريخ تأسيس الشركة")
    if d["law"]=="72":
        c["founded"]=""
        select(c,"system","نظام الشركة",list(SYSTEMS),display=lambda x:SYSTEMS[x])
        if not is_ns(d):select(d,"started","هل بدأت الشركة النشاط؟",["","نعم","لا"])
    if requires_address(d):text(c,"address","عنوان الشركة / موقع ممارسة النشاط")
    if is_ns(d):text(c,"activity","نشاط الشركة تفصيليًا")
def screen_people(d):
    st.subheader("بيانات الأجانب");st.caption("الاسم والجنسية والوظيفة أو الصفة ورقم جواز السفر.")
    if d["law"]=="72":
        with st.expander("رفع كشف Excel",expanded=False):
            st.download_button("تنزيل قالب Excel",template(),"foreign_workers_template.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",key=k("excel_template"))
            f=st.file_uploader("اختر الملف",type=["xlsx"],key=k("excel"))
            if f and st.button("قراءة واستبدال جدول الأجانب من الملف",key=k("excel_apply")):
                try:d["people"]=read_workers(BytesIO(f.getvalue()));ss.epoch+=1;st.rerun()
                except Exception as e:st.error(str(e))
    n=len(clean_persons(d));st.caption(f"عدد السجلات المدخلة: {n}")
    if st.button("＋ إضافة أجنبي",key=k("add_person")):d["people"].append(empty_person());st.rerun()
    for i,p in enumerate(d["people"]):
        prefix="p_"+p["id"]+"_"
        with st.expander(f"{i+1}. {p.get('name') or 'أجنبي جديد'}",expanded=(len(d["people"])<=2 or i==len(d["people"])-1)):
            a,b=st.columns(2)
            with a:text(p,"name","الاسم طبقًا لجواز السفر",prefix)
            with b:text(p,"nationality","الجنسية",prefix,help="اكتب الجنسية كما وردت في الجواز.")
            a,b=st.columns(2)
            with a:
                if d["law"]=="159" or is_ns(d):select(p,"job","الصفة",[""]+roles(d),prefix+d["company"]["shape"]+"_")
                elif d["law"]=="72" and d.get("started")=="لا":
                    select(p,"job","الوظيفة قبل بدء النشاط",[""]+PRESTART_JOBS,prefix+"prestart_")
                else:text(p,"job","الوظيفة",prefix)
            with b:text(p,"passport","رقم جواز السفر",prefix)
            if d["law"]=="159":
                if p.get("name") and len(identity_name(p["name"]).split())<4:st.caption("يفضل الاسم الرباعي إن وُجد في جواز السفر.")
                issues,exact=identity_conflicts(p,data()["Foreigners"])
                if issues:
                    for issue in issues:st.warning(issue)
                    identity_fp=stable("identity-check",*identity_key(p))
                    if p.get("identity_fingerprint")!=identity_fp:
                        p["identity_confirmed"]="";p["identity_reason"]="";p["identity_fingerprint"]=identity_fp
                    yn(p,"identity_confirmed","هل تحققت من الهوية طبقًا للمستندات؟",prefix+identity_fp+"_")
                    if p.get("identity_confirmed")=="نعم":text(p,"identity_reason","سبب اختلاف البيانات",prefix+identity_fp+"_")
                elif exact:st.success("الاسم والجنسية والجواز يطابقون سجلًا سابقًا.")
                else:
                    p["identity_confirmed"]="";p["identity_reason"]=""
            if is_recruit(d) and len(d["people"])==1:text(p,"arabic_name","الاسم باللغة العربية طبقًا للمستند",prefix)
            if is_ns(d):dt_field(p,"passport_expiry","انتهاء جواز السفر",prefix)
            if is_renew(d):
                a,b=st.columns(2)
                with a:text(p,"previous_license","رقم ترخيص العمل السابق",prefix)
                with b:dt_field(p,"previous_expiry","تاريخ انتهاء الترخيص",prefix)
                text(p,"previous_license_secondary","رقم الترخيص الثاني على الكارت (إن وجد)",prefix)
            if st.button("حذف السجل",key=k(prefix+"delete")):
                d["people"].pop(i)
                if not d["people"]:d["people"]=[empty_person()]
                st.rerun()
    if len(d["people"])>1:st.dataframe([{"الاسم":p["name"],"الجنسية":p["nationality"],"الوظيفة":p["job"],"الجواز":p["passport"]} for p in d["people"]],hide_index=True,use_container_width=True)
def wage_fields(d,with_wages=True):
    a,b=st.columns(2)
    with a:text(d,"egy","عدد العمالة المصرية المؤمن عليها")
    with b:text(d,"foreign","عدد العمالة الأجنبية (من واقع الكشف)")
    if with_wages:
        a,b=st.columns(2)
        with a:text(d,"egy_pay","أجور العمالة المصرية")
        with b:text(d,"foreign_pay","أجور العمالة الأجنبية")
    v=labor_result(d);a,b=st.columns(2)
    a.metric("إجمالي العمالة",str(v["total_people"]) if v["total_people"] is not None else "—")
    b.metric("نسبة العمالة الأجنبية",f'{v["foreign_pct"]:.2f}%' if v["foreign_pct"] is not None else "—")
    if with_wages:
        a,b=st.columns(2);a.metric("إجمالي الأجور",str(v["total_pay"]) if v["total_pay"] is not None else "—");b.metric("نسبة أجور الأجانب",f'{v["pay_pct"]:.2f}%' if v["pay_pct"] is not None else "—")
    st.caption("النسب محسوبة من إجمالي المصريين والأجانب. راجع ما إذا كان الكشف يتضمن طالبي الترخيص.")
def per_person_checks(d):
    s=d["service"]
    for i,p in enumerate(clean_persons(d)):
        prefix="check_"+p["id"]+"_"
        with st.expander(f"{i+1}. {p['name']} — مراجعة الفرد",expanded=len(clean_persons(d))==1):
            if d["law"]=="159" or s in ("proceed","extend","extract","ns_extract","ns_renew"):
                select(p,"security","الموقف الأمني (الاستعلام خارج البرنامج)",SECURITY,prefix)
                if p["security"] in ("رقم صادر","موافقة نهائية"):
                    dt_field(p,"security_date","تاريخ ورود النتيجة",prefix)
            if d["law"]=="159" and ("فلسطين" in p["nationality"] or "عراق" in p["nationality"]):
                yn(p,"annual","استيفاء لجنة الموقف التنفيذي السنوية والموافقة الأمنية؟",prefix)
            if d["law"]=="72" and s=="extract" and len(clean_persons(d))==1:
                dt_field(p,"proceed_letter_date","تاريخ توصية السير السابقة (إن وجدت)",prefix)
            if d["law"]=="72" and s in ("proceed","extend"):
                dt_field(p,"first_start","تاريخ بداية المهلة الأولى (اختياري)",prefix)
                if s=="extend":
                    yn(p,"prior_extended","هل سبق مد المهلة في الدورة الحالية؟",prefix)
                    dt_field(p,"deadline_start","تاريخ بداية المد الفعلي لدى القوى العاملة (اختياري)",prefix)
                else:dt_field(p,"deadline_start","بداية المهلة الفعلية لدى القوى العاملة (اختياري)",prefix)
                dd=deadline(p,s)
                if dd["end"]:st.info("تاريخ استرشادي — بداية المرحلة: "+dd["start"]+" — نهايتها: "+dd["end"])
                st.caption("التاريخ لا يمنع تقديم مد المهلة مبكرًا؛ راجع الموعد الفعلي لدى القوى العاملة.")
            if is_ns(d):
                yn(p,"ownership_clear","إثبات عدم المساهمة/الشراكة أو تمثيل شخصية اعتبارية؟",prefix)
                yn(p,"management_right","إثبات حق الإدارة والتوقيع؟",prefix)
            if d["law"]=="72" and not is_ns(d) and any(x in norm(p["nationality"]) for x in ["باكستان","هند","سريلانكا","فلبين","بنغلاديش","بنجلاديش","اندونيس","ميانمار","نيبال","تايلاند"]):
                yn(p,"experience","شهادة خبرة موثقة؟",prefix)
                if not any(x in norm(p["nationality"]) for x in ["نيبال","تايلاند"]):yn(p,"contract","عقد عمل موثق؟",prefix)
            if d["law"]=="72" and not is_ns(d) and any(x in p["job"] for x in ["طبيب","تمريض","مهندس","طيار","مدرب","مدرس"]):yn(p,"profession_approval","موافقة جهة مزاولة المهنة عند اللزوم؟",prefix)
def screen_checks(d):
    st.subheader("مراجعة الضوابط")
    s=d["service"];c=d["company"]
    if d["law"]=="159":
        a,b=st.columns(2)
        with a:text(d,"capital","رأس المال المسدد")
        with b:select(d,"capital_currency","عملة رأس المال",["USD","EGP"],display=lambda x:"دولار أمريكي" if x=="USD" else "جنيه مصري")
        if d["capital_currency"]=="EGP":
            st.link_button("التحقق من أسعار الصرف — البنك المركزي المصري","https://www.cbe.org.eg/en/economic-research/statistics/exchange-rates/historical-data")
            a,b=st.columns(2)
            with a:text(d,"fx_egp_per_usd","سعر الدولار المعتمد بالجنيه")
            with b:dt_field(d,"fx_date","تاريخ سعر الصرف المعتمد")
            text(d,"fx_source","مصدر السعر (البنك / المستند المعتمد)")
            converted=capital_usd159(d)
            st.metric("رأس المال المعادل بالدولار",f"{converted:,.2f} USD" if converted is not None else "—")
            # Tie confirmation to observed capital, rate, date and source, not a stale checkbox.
            fingerprint=json.dumps([d.get(x,"") for x in ("capital","fx_egp_per_usd","fx_date","fx_source")],ensure_ascii=False)
            if d.get("fx_fingerprint")!=fingerprint:d["fx_confirmed"]="";d["fx_fingerprint"]=fingerprint
            checked=st.checkbox("تحققت من سعر الصرف طبقًا للمصدر المعتمد",value=d.get("fx_confirmed")=="نعم",key=k("fx_verified_"+stable("fx",fingerprint)))
            d["fx_confirmed"]="نعم" if checked else "لا"
        text(d,"used_permits","عدد التراخيص الحالية")
        limit=cap159(d);used=num(d.get("used_permits"));a,b=st.columns(2);a.metric("الحد الأقصى المبدئي","—" if limit is None else limit);b.metric("المتبقي","—" if limit is None or used is None else int(max(0,limit-used)))
        f=date(c.get("founded"));r=date(d["request_date"])
        if f and r and date(add_months(f,12))<r:select(d,"executive","الموقف التنفيذي للشركة",["","لجنة موقف تنفيذي","مستندات جدية","غير مستوفى"])
        select(d,"term","مدة التوصية (بالأشهر)",["3","6","12"])
    elif is_ns(d):
        st.markdown("**شروط غير المساهمين والوزن النسبي**")
        select(d,"term","مدة التوصية",["12","36"],display=lambda x:"سنة واحدة" if x=="12" else "ثلاث سنوات")
        a,b=st.columns(2)
        with a:text(d,"capital_egp","رأس المال المسدد المعادل بالجنيه المصري")
        with b:text(d,"used_permits","عدد الحاصلين على تراخيص عمل بالشركة")
        if d["term"]=="36":text(d,"capital_usd","رأس المال المسدد أو المؤدى المعادل بالدولار")
        select(d,"capital_evidence","إثبات رأس المال",["","المبالغ المؤداة بالسجل التجاري","شهادة إيداع بنكي","شهادة قطاع الأداء الاقتصادي"])
        if d["term"]=="12":wage_fields(d,False)
        else:text(d,"egy","عدد العمالة المصرية المؤمن عليها")
        select(d,"weight_activity","تصنيف النشاط من القائمة المعتمدة",[""]+ACTIVITIES)
        select(d,"weight_location","تصنيف موقع ممارسة النشاط من الخريطة",[""]+LOCATIONS)
        w=ns_weight(d);a,b,c1,c2=st.columns(4)
        for col,name,key in [(a,"رأس المال","capital"),(b,"العمالة","workers"),(c1,"النشاط","activity"),(c2,"الموقع","location")]:col.metric(name,"—" if w[key] is None else f"{w[key]}%")
        st.metric("إجمالي الوزن النسبي","—" if w["total"] is None else f"{w['total']}%")
        st.caption("فئة 100–500 عامل = 20% وفق الجدول التفصيلي وكود Excel الأصلي؛ قيد الاعتماد النهائي.")
        if d["term"]=="36":st.metric("الحد المبدئي لاستحقاق ثلاث سنوات","—" if ns_three_limit(d) is None else ns_three_limit(d))
        select(d,"executive","إثبات الجدية",["","لجنة موقف تنفيذي","لجنة بدء نشاط","غير مستوفى"])
        dt_field(d,"last_committee","تاريخ آخر لجنة معاينة")
        if d["company"]["shape"]=="مساهمة":dt_field(d,"board_end","انتهاء مدة مجلس الإدارة")
        with st.expander("المستندات الإضافية (للمراجعة)"):
            dt_field(d,"social_date","تاريخ برنت التأمينات");dt_field(d,"company_end","انتهاء مدة الشركة");dt_field(d,"register_date","تاريخ إصدار مستخرج السجل");dt_field(d,"register_renewal","تاريخ تجديد السجل");text(d,"possession","سند الحيازة ومدته")
    else:
        if s in ("recruit","recruit_fixed","extract","renew"):
            if d.get("started")=="نعم":
                yn(d,"social","هل يوجد بيان تأمينات حديث؟");yn(d,"wages","هل يوجد كشف العمالة والأجور؟")
                if s in ("extract","renew"):dt_field(d,"social_date","تاريخ بيان التأمينات")
                wage_fields(d)
            else:
                select(d,"executive","هل توجد لجنة إثبات الجدية عند اللزوم؟",["","نعم","لا","غير منطبق"],display=lambda x:"معفاة من الشرط وفق الضوابط" if x=="غير منطبق" else x or "اختر")
                st.info("قبل بدء النشاط: الوظائف المحددة فقط؛ لا تطبق نسب العمالة والأجور في هذه المرحلة.")
        if s=="recruit_fixed":
            dt_field(d,"duration_start","بداية مدة الاستقدام");dt_field(d,"duration_end","نهاية مدة الاستقدام")
        if s in ("proceed","extend"):
            yn(d,"recruit_approval","موافقة الاستقدام؟");yn(d,"exempt","إعفاء من الاستقدام؟");yn(d,"security_proof","إثبات تقديم الاستعلام الأمني؟")
            st.info("السير: 6 أشهر. مد المهلة: 6 أشهر أخرى فقط، ثم إعادة الدورة كاملة عند استمرار عدم ورود الرد.")
        d["term"]="6" if s in ("proceed","extend") else "12"
    per_person_checks(d)
def screen_review(d):
    st.subheader("معاينة الطلب والمستندات")
    a,b,c=st.columns(3);a.metric("القانون",d["law"]);b.metric("عدد الأجانب",len(clean_persons(d)));c.metric("مراجعة الطلب",d["status"])
    st.write("**الشركة:**",d["company"]["name"]);st.write("**الخدمة:**",label(d))
    st.dataframe([{"الاسم":p["name"],"الجنسية":p["nationality"],"الصفة / الوظيفة":p["job"],"رقم الجواز":p["passport"],"الأمن":p["security"]} for p in clean_persons(d)],hide_index=True,use_container_width=True)
    err,warn=review(d,data()["Foreigners"])
    for x in err:st.error(x)
    for x in warn:st.warning(x)
    if not err:st.success("اجتاز الطلب قواعد المراجعة المبرمجة مبدئيًا.")
    select(d,"status","حالة الطلب",STATUS,prefix="review_")
    d["notes"]=st.text_area("ملاحظات الموظف",value=d.get("notes",""),key=k("notes"))
    st.markdown("**القوالب المرتبطة**")
    entries=plan(d)
    for file,ps in entries:
        if (BASE/file).is_file():st.write("✓",file,"—",len(ps),"مستفيد")
        else:st.warning("قالب قيد الاستكمال: "+file)
    if not entries:st.info("القالب يحدد عند استكمال البيانات.")
    missing=not entries or any(not (BASE/f).is_file() for f,_ in entries)
    if st.button("حفظ الطلب",type="primary",key=k("save_review"),disabled=bool(err and d["status"]!="مسودة")):
        if save(d):st.rerun()
    if not err and not missing:
        if not d["request_no"]:st.info("احفظ الطلب أولًا لتخصيص الرقم التلقائي.")
        else:
            if st.button("تجهيز نسخة Word التجريبية",key=k("generate")):
                # Render before marking prepared, so a broken template cannot mark a request complete.
                try:
                    generated=bundle(d,str(cfg.get("signer_name","")))
                except Exception as e:st.error("تعذر توليد المستند: "+str(e))
                else:
                    if save(d,"تم إعداد المستندات"):
                        ss.document_bytes=generated;ss.document_id=ss.draft["id"];ss.document_revision=ss.draft["revision"];ss.document_snapshot=json.dumps(ss.draft,ensure_ascii=False,sort_keys=True);ss.pop(k("review_status"),None);st.rerun()
            if ss.get("document_id")==d["id"] and ss.get("document_revision")==d["revision"] and ss.get("document_snapshot")==json.dumps(d,ensure_ascii=False,sort_keys=True):
                st.download_button("تنزيل مستندات Word",ss.document_bytes,f'{d["request_no"]}_Word_PILOT.zip',mime="application/zip",key=k("download_word"))
    elif missing:st.caption("يبقى الحفظ متاحًا؛ إصدار المستندات محجوب حتى وصول القالب.")
def wizard():
    if "draft" not in ss:new()
    d=ss.draft
    st.title("تسجيل / استكمال طلب")
    a,b,c=st.columns(3);a.caption("رقم الطلب");a.write(d["request_no"] or "يخصص تلقائيًا عند الحفظ");b.caption("الموظف");b.write(d["employee_name"]);c.caption("الخدمة الحالية");c.write(label(d))
    steps=["القانون والخدمة","بيانات الشركة","بيانات الأجانب","مراجعة الضوابط","المعاينة والإصدار"]
    st.progress((ss.step+1)/5,text=f"الخطوة {ss.step+1} من 5 — {steps[ss.step]}")
    with st.container(border=True):
        [screen_service,screen_company,screen_people,screen_checks,screen_review][ss.step](d)
    a,b,c=st.columns([1,1,1])
    if ss.step>0 and a.button("السابق",key=k("back"),use_container_width=True):ss.step-=1;st.rerun()
    if ss.step in (1,2,3) and b.button("حفظ مسودة",key=k("draft_save"),use_container_width=True):
        if save(d,"مسودة"):st.rerun()
    if ss.step<4 and c.button("التالي",type="primary",key=k("next"),use_container_width=True):
        errors=[]
        if ss.step==0 and d.get("service") not in SERVICES.get(d.get("law"),{}):errors=["اختر القانون والخدمة."]
        elif ss.step==1:errors=company_errors(d)
        elif ss.step==2:errors=person_errors(d)+identity_errors(d,data(True)["Foreigners"])
        elif ss.step==3:errors,_=review(d,data(True)["Foreigners"])
        if errors:
            for e in errors:st.error(e)
            return
        ss.step+=1;st.rerun()
def deadlines_page():
    st.title("متابعة المهل والاستعلامات")
    snap=data();requests={r["id"]:r for r in snap["Requests"]};persons={r["id"]:r for r in snap["Request_Persons"]}
    latest={}
    for r in snap["Deadlines"]:
        if r["is_active"]!="1":continue
        # Keep one latest stage per worker/cycle.
        prior=latest.get(r["cycle_id"])
        if prior is None or int(r["stage"])>int(prior["stage"]):latest[r["cycle_id"]]=r
    if not latest:st.info("لم تسجل مهل بعد.");return
    for r in sorted(latest.values(),key=lambda x:x["end"]):
        req=requests.get(r["request_id"]);p=persons.get(r["request_person_id"])
        if not req or not p:continue
        expired=bool(r["end"] and r["end"]<=today());approved=r["security_status"]=="موافقة نهائية"
        state="وردت الموافقة" if approved else ("انتهت — إعادة الدورة" if expired and r["stage"]=="2" else "انتهت — إمكانية المد" if expired else "مهلة سارية" if r["end"] else "التاريخ غير محدد")
        with st.container(border=True):
            st.write(f"**{p['name']} — {req['company_name']}**")
            st.caption(f"{req['request_no']} — المرحلة {r['stage']} — بداية {r['start']} — نهاية {r['end']} — {state}")
            a,b=st.columns(2)
            if a.button("فتح الطلب",key="dl_"+r["id"]):load_request(req)
            if not approved and r["stage"]=="1" and b.button("بدء طلب مد مهلة",key="ext_"+r["id"]):
                old=json.loads(req["payload_json"]);nd=new_request(user);nd["law"]="72";nd["service"]="extend";nd["term"]="6";nd["company"]=old["company"].copy();nd["started"]=old.get("started","");nd["recruit_approval"]=old.get("recruit_approval","");nd["exempt"]=old.get("exempt","");nd["security_proof"]=old.get("security_proof","");nd["related_request_id"]=req["id"]
                original=next((q for q in old["people"] if req["id"]+":"+q["id"]==r["request_person_id"]),None)
                pp=(original or empty_person()).copy();pp.update(id=uid(),first_start=r["first_start"],cycle_id=r["cycle_id"],prior_extended="لا",security="لم يرد",deadline_start="")
                nd["people"]=[pp];new(nd)
def users_page():
    if user["role"]!="admin":st.error("غير مصرح.");return
    st.title("إدارة الموظفين")
    us=data()["Users"];st.dataframe([{"المستخدم":u["username"],"الاسم":u["display_name"],"الصلاحية":u["role"],"نشط":u["active"]=="1"} for u in us],hide_index=True,use_container_width=True)
    with st.form("add_user"):
        username=st.text_input("اسم المستخدم الجديد");name=st.text_input("اسم الموظف");role=st.selectbox("الصلاحية",["employee","admin"]);pwd=st.text_input("كلمة المرور (8 أحرف على الأقل)",type="password")
        if st.form_submit_button("إضافة حساب"):
            if not username.strip() or not name.strip() or len(pwd)<8:st.error("استكمل البيانات.")
            else:
                try:save_user(repo,dict(id=uid(),username=username.strip(),display_name=name.strip(),role=role,password_hash=hash_password(pwd),active="1",updated_at=stamp()),user);invalidate();message("تمت إضافة الحساب.");st.rerun()
                except Exception as e:st.error(str(e))
    with st.form("update_user"):
        u=st.selectbox("تعديل حساب",us,format_func=lambda x:x["display_name"]+" — "+x["username"]);active=st.checkbox("تفعيل الحساب",value=True);newpass=st.text_input("كلمة مرور جديدة (اختياري)",type="password")
        if st.form_submit_button("حفظ التعديل"):
            if u["id"]==user["id"] and not active:st.error("لا يمكنك تعطيل حسابك الحالي.")
            elif newpass and len(newpass)<8:st.error("كلمة المرور قصيرة.")
            else:
                patch={**u,"active":"1" if active else "0","updated_at":stamp()}
                if newpass:patch["password_hash"]=hash_password(newpass)
                try:save_user(repo,patch,user);invalidate();message("تم تعديل الحساب.");st.rerun()
                except Exception as e:st.error(str(e))
with st.sidebar:
    st.header("تراخيص العمل")
    st.caption(f"{user['display_name']} — {__version__}")
    st.caption("Google Sheets" if mode=="google" else "قاعدة SQLite محلية تجريبية")
    for pg,caption in [("home","الرئيسية"),("new","تسجيل / استكمال طلب"),("continue","المسودات"),("archive","البحث والأرشيف"),("deadlines","متابعة المهل")]+([("users","إدارة الموظفين")] if user["role"]=="admin" else []):
        if st.button(caption,key="nav_"+pg,use_container_width=True,type="primary" if ss.get("page")==pg else "secondary"):go(pg)
    if st.button("طلب جديد مستقل",use_container_width=True,key="nav_new_fresh"):new()
    if st.button("تسجيل خروج",use_container_width=True):logout()
st.caption("بيئة اختبار — المستندات غير معتمدة للإصدار الرسمي. لا تستخدم بيانات حكومية فعلية على استضافة غير معتمدة.")
if ss.get("flash"):st.success(ss.pop("flash"))
try:
    {"home":home,"new":wizard,"continue":lambda:records_page(True),"archive":records_page,"deadlines":deadlines_page,"users":users_page}.get(ss.get("page","home"),home)()
except (StorageError,Conflict) as e:st.error(str(e))
