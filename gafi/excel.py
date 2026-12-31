from io import BytesIO
from openpyxl import Workbook,load_workbook
from .domain import empty_person,norm
HEADERS=["الاسم","الجنسية","الوظيفة","رقم جواز السفر"]
ALIASES=[{"الاسم","اسم","اسم العامل","اسم الاجنبي","name"},{"الجنسيه","nationality"},{"الوظيفه","المسمى الوظيفي","job","position"},{"رقم جواز السفر","رقم الجواز","جواز السفر","passport","passport number"}]
def template():
    w=Workbook();s=w.active;s.title="العمالة";s.sheet_view.rightToLeft=True;s.append(HEADERS)
    for i in range(1,5):s.column_dimensions[chr(64+i)].width=28
    # Passport identifiers must be entered as text to preserve leading zeros.
    for r in range(2,1002):s.cell(r,4).number_format="@"
    b=BytesIO();w.save(b);return b.getvalue()
def read_workers(file):
    w=load_workbook(file,read_only=True,data_only=True)
    try:
        rows=iter(w.active.iter_rows(values_only=True));h=[norm(v) for v in next(rows,[])]
        idx=[next((i for i,v in enumerate(h) if v in a),-1) for a in ALIASES]
        if -1 in idx:raise ValueError("الصف الأول يجب أن يحتوي على الأعمدة الأربعة المطلوبة.")
        result=[]
        for rn,row in enumerate(rows,2):
            vals=[str(row[i] if i<len(row) and row[i] is not None else "").strip() for i in idx]
            if not any(vals):continue
            if not all(vals):raise ValueError(f"الصف {rn}: توجد خانات ناقصة.")
            if not isinstance(row[idx[3]],str):raise ValueError(f"الصف {rn}: رقم الجواز يجب أن يكون نصًا لحماية الأصفار.")
            p=empty_person();p.update(zip(("name","nationality","job","passport"),vals));result.append(p)
            if len(result)>1000:raise ValueError("الحد التجريبي 1000 سجل في الملف.")
        if not result:raise ValueError("الملف فارغ.")
        return result
    finally:w.close()
