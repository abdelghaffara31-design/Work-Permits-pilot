const SCHEMA = {"Companies": ["id", "law", "name", "name_normalized", "shape", "owner_type", "founded", "system", "address", "activity", "updated_at"], "Foreigners": ["id", "name", "arabic_name", "nationality", "passport", "passport_expiry", "updated_at"], "Requests": ["id", "request_no", "revision", "law", "service", "company_id", "company_name", "request_date", "employee_id", "employee_name", "status", "requested_term", "created_at", "updated_at", "payload_json"], "Request_Persons": ["id", "request_id", "foreigner_id", "name", "arabic_name", "nationality", "job", "passport", "is_active", "row_order"], "Security_Status": ["id", "request_id", "request_person_id", "status", "reference", "approval_date", "annual_executive_security", "is_active"], "Work_Permits": ["id", "request_id", "request_person_id", "previous_license", "previous_expiry", "recommended_term", "is_active"], "Deadlines": ["id", "request_id", "request_person_id", "company_id", "foreigner_id", "cycle_id", "stage", "first_start", "start", "end", "security_status", "is_active"], "Users": ["id", "username", "display_name", "role", "password_hash", "active", "updated_at"], "Audit_Log": ["id", "request_id", "employee_id", "employee_name", "action", "revision", "timestamp", "note"]};
// Enable the Advanced Google Sheets service before setup(). See README_AR.md.
const CHILDREN = ['Request_Persons','Security_Status','Work_Permits','Deadlines'];
function props_() {
  const p=PropertiesService.getScriptProperties();
  const id=p.getProperty('SHEET_ID'), key=p.getProperty('SHARED_SECRET');
  if(!id||!key||key.length<32) throw Error('Gateway is not configured.');
  return {id,key};
}
function setup() {
  const {id}=props_(), ss=SpreadsheetApp.openById(id);
  for (const [name,columns] of Object.entries(SCHEMA)) {
    let sh=ss.getSheetByName(name);
    if(!sh)sh=ss.insertSheet(name);
    if(sh.getLastRow()===0){sh.getRange(1,1,1,columns.length).setValues([columns]);sh.setFrozenRows(1);}
    else if(JSON.stringify(sh.getRange(1,1,1,columns.length).getValues()[0])!==JSON.stringify(columns))throw Error('Schema mismatch: '+name);
  }
}
function json_(obj){return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);}
function secureEq_(x,y){if(typeof x!=='string'||typeof y!=='string'||x.length!==y.length)return false;let d=0;for(let i=0;i<x.length;i++)d|=x.charCodeAt(i)^y.charCodeAt(i);return d===0;}
function sign_(body,key){return Utilities.computeHmacSha256Signature(body,key,Utilities.Charset.UTF_8).map(b=>('0'+((b+256)%256).toString(16)).slice(-2)).join('');}
function snapshot_(ss){
  const result={};
  for(const [name,cols] of Object.entries(SCHEMA)){
    const sh=ss.getSheetByName(name);if(!sh)throw Error('Run setup first.');
    const raw=sh.getRange(1,1,Math.max(1,sh.getLastRow()),cols.length).getValues();
    if(JSON.stringify(raw.shift())!==JSON.stringify(cols))throw Error('Schema changed: '+name);
    result[name]=raw.filter(row=>String(row[0]).trim()).map(row=>Object.fromEntries(cols.map((c,i)=>[c,String(row[i]??'')])));
  }
  return result;
}
function clean_(table,r){return Object.fromEntries(SCHEMA[table].map(c=>[c,String(r[c]??'')]));}
function conflict_(m){let e=Error(m);e.conflict=true;throw e;}
function nextNo_(rows,year){const prefix='WP-'+year+'-';let n=0;for(const r of rows){if(r.request_no.startsWith(prefix)){const a=r.request_no.slice(prefix.length);if(/^\d+$/.test(a))n=Math.max(n,Number(a));}}return prefix+String(n+1).padStart(5,'0');}
function prepare_(snapshot,p){
  if(!p||!p.op_id||!p.actor||!p.actor.id)throw Error('Invalid transaction.');
  const oldAudit=snapshot.Audit_Log.find(x=>x.id===p.op_id);
  if(oldAudit)return {changes:{},result:p.kind==='request'?snapshot.Requests.find(r=>r.id===p.request_id):{ok:true}};
  const now=new Date().toISOString();
  if(p.kind==='user'){
    const u=clean_('Users',p.user),old=snapshot.Users.find(x=>x.username.toLowerCase()===u.username.toLowerCase());
    if(old&&old.id!==u.id)conflict_('اسم المستخدم موجود بالفعل.');
    return {changes:{Users:[u],Audit_Log:[clean_('Audit_Log',{id:p.op_id,employee_id:p.actor.id,employee_name:p.actor.display_name,action:'user_upsert',timestamp:now,note:u.username})]},result:{ok:true}};
  }
  if(p.kind!=='request')throw Error('Unknown transaction.');
  const old=snapshot.Requests.find(x=>x.id===p.request_id),exp=Number(p.expected_revision);
  if(Number(old?old.revision:0)!==exp)conflict_('تم تعديل الطلب بواسطة موظف آخر. أعد فتحه قبل الحفظ.');
  const allowed=['Companies','Foreigners','Requests',...CHILDREN];
  const changes={};
  for(const t of allowed){if(p.rows[t]&&p.rows[t].length)changes[t]=p.rows[t].map(r=>clean_(t,r));}
  if(!changes.Requests||changes.Requests.length!==1||changes.Requests[0].id!==p.request_id)throw Error('Invalid request row.');
  for(const dl of (changes.Deadlines||[])){if(dl.stage==='2'&&dl.cycle_id&&snapshot.Deadlines.some(x=>x.cycle_id===dl.cycle_id&&x.stage==='2'&&x.is_active==='1'&&x.request_id!==p.request_id))conflict_('سبق تسجيل مد مهلة لهذه الدورة.');}
  if(changes.Foreigners){changes.Foreigners=changes.Foreigners.filter(f=>{const old=snapshot.Foreigners.find(x=>x.id===f.id);return !old||[old.name,old.nationality,old.passport].join('|').trim().toLowerCase()===[f.name,f.nationality,f.passport].join('|').trim().toLowerCase();});}
  const r=changes.Requests[0];r.revision=String(exp+1);r.request_no=old?old.request_no:nextNo_(snapshot.Requests,r.request_date.slice(0,4));r.updated_at=now;
  if(old){r.created_at=old.created_at;r.employee_id=old.employee_id;r.employee_name=old.employee_name;}
  const d=JSON.parse(r.payload_json);Object.assign(d,{request_no:r.request_no,revision:exp+1,created_at:r.created_at,employee_id:r.employee_id,employee_name:r.employee_name});r.payload_json=JSON.stringify(d);
  for(const table of CHILDREN){const ids=new Set((changes[table]||[]).map(x=>x.id));for(const v of snapshot[table]){if(v.request_id===p.request_id&&v.is_active==='1'&&!ids.has(v.id)){if(!changes[table])changes[table]=[];changes[table].push({...v,is_active:'0'});}}}
  changes.Audit_Log=[clean_('Audit_Log',{id:p.op_id,request_id:p.request_id,employee_id:p.actor.id,employee_name:p.actor.display_name,action:'request_save',revision:exp+1,timestamp:now,note:r.status})];
  return {changes,result:r};
}
function apply_(id,ss,changes){
  const requests=[];
  for(const [table,rows] of Object.entries(changes)){
    if(!SCHEMA[table])throw Error('Invalid table.');
    const sh=ss.getSheetByName(table),sid=sh.getSheetId(),cols=SCHEMA[table];
    const ids=sh.getLastRow()>1?sh.getRange(2,1,sh.getLastRow()-1,1).getValues().map(x=>String(x[0])):[];
    let append=[];
    for(const row of rows){
      if(!row.id)throw Error('Missing key.');
      const values=cols.map(c=>({userEnteredValue:{stringValue:String(row[c]??'')}}));
      const index=ids.indexOf(row.id);
      if(index>=0)requests.push({updateCells:{start:{sheetId:sid,rowIndex:index+1,columnIndex:0},rows:[{values}],fields:'userEnteredValue'}});
      else append.push({values});
    }
    if(append.length)requests.push({appendCells:{sheetId:sid,rows:append,fields:'userEnteredValue'}});
  }
  if(requests.length)Sheets.Spreadsheets.batchUpdate({requests},id);
}
function doGet(){return json_({ok:false,message:'POST only'});}
function doPost(e){
  let lock;
  try{
    const {id,key}=props_();const envelope=JSON.parse(e.postData.contents);
    if(typeof envelope.body!=='string'||!secureEq_(sign_(envelope.body,key),envelope.signature))return json_({ok:false,message:'Unauthorized'});
    const p=JSON.parse(envelope.body);
    if(!Number.isFinite(p.timestamp)||Math.abs(Date.now()/1000-p.timestamp)>300)return json_({ok:false,message:'Expired request'});
    // The endpoint is only used by the private Streamlit server. Never publish its secret.
    lock=LockService.getScriptLock();lock.waitLock(30000);
    const ss=SpreadsheetApp.openById(id),snapshot=snapshot_(ss);
    if(p.action==='snapshot')return json_({ok:true,data:snapshot});
    if(p.action==='commit'){const {changes,result}=prepare_(snapshot,p.data);apply_(id,ss,changes);return json_({ok:true,data:result});}
    return json_({ok:false,message:'Invalid action'});
  }catch(err){return json_({ok:false,code:err.conflict?'conflict':'error',message:err.conflict?err.message:'تعذر تنفيذ العملية؛ راجع إعداد البوابة أو سجل التنفيذ.'});}
  finally{if(lock&&lock.hasLock())lock.releaseLock();}
}
