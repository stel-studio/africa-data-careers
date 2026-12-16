import concurrent.futures, datetime, html, json, os, pathlib, re, urllib.parse, urllib.request, unicodedata
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from langdetect import detect, DetectorFactory, LangDetectException
DetectorFactory.seed=0
ROOT=pathlib.Path(__file__).resolve().parents[1]
P=ROOT/"docs/jobs.json"
D=json.loads(P.read_text())
C=json.loads((ROOT/"docs/sources.json").read_text())
NOW=datetime.datetime.now(datetime.timezone.utc)
TODAY=NOW.date().isoformat()
def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD",str(s or "").lower()) if not unicodedata.combining(c))
class TextHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
        self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):self.skip+=1
        elif tag in ("p","br","div","li","tr","h1","h2","h3","h4","section"):self.parts.append(" ")
    def handle_endtag(self,tag):
        if tag in ("script","style"):self.skip=max(0,self.skip-1)
        elif tag in ("p","div","li","tr","h1","h2","h3","h4","section"):self.parts.append(" ")
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)
def clean(s):
    t=str(s or "")
    for _ in range(3):
        u=html.unescape(t)
        if u==t:break
        t=u
    if re.search(r"[ÃÂâð]",t):
        for codec in ("cp1252","latin1"):
            try:
                fixed=t.encode(codec).decode("utf-8")
                if sum(fixed.count(c) for c in "ÃÂâð")<sum(t.count(c) for c in "ÃÂâð"):t=fixed;break
            except UnicodeError:pass
    parser=TextHTML()
    try:parser.feed(t);parser.close();t="".join(parser.parts)
    except Exception:t=re.sub(r"<[^>]*>"," ",t)
    t=html.unescape(t)
    t=re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff\ufffd]","",t)
    t="".join(c for c in t if unicodedata.category(c) not in ("Cc","Cs") or c.isspace())
    t=unicodedata.normalize("NFC",t)
    return re.sub(r"\s+"," ",t).strip()
def job_language(title,description):
    # Reject ads requiring a language beyond French and English when explicitly mandatory.
    n=norm(description)
    foreign=r"(?:german|deutsch|allemand|dutch|neerlandais|nederlands|spanish|espagnol|espanol|italian|italien|portuguese|portugais|polish|polonais|swedish|suedois|danish|danois|norwegian|norvegien|finnish|finnois|czech|tcheque|arabic|arabe|mandarin|chinese|chinois|romanian|roumain|greek|grec)"
    if re.search(r"\b(?:fluent in|fluency in|native speaker of|native level of|maitrise obligatoire du|maitrise indispensable du|couramment le|parler couramment|obligatoire de parler)\s+"+foreign+r"\b",n):return None
    if re.search(r"\b"+foreign+r"\s+(?:is\s+)?(?:required|mandatory|essential|fluency required|obligatoire|indispensable)\b",n):return None
    body=clean(description)
    sample=body[:4000] if len(body)>=80 else clean(title+" "+body)
    if len(re.findall(r"[A-Za-zÀ-ÿ]{2,}",sample))<8:return None
    try:
        lang=detect(sample)
        return lang if lang in ("fr","en") else None
    except LangDetectException:return None
def geo(loc):
    n=norm(loc)
    hits=[]
    for fr,en,extra,region in C["countries"]:
        aliases=[re.escape(norm(fr)),re.escape(norm(en))]
        if extra: aliases.append(extra)
        if re.search(r"\b(?:"+"|".join(aliases)+r")\b",n): hits.append((fr,region))
    # Resolve names that include other countries
    for broad,specific in [("Soudan","Soudan du Sud"),("Guinée","Guinée-Bissau"),("Guinée","Guinée équatoriale"),("Congo","RDC")]:
        if any(x[0]==specific for x in hits): hits=[x for x in hits if x[0]!=broad]
    if hits:
        return (hits[0][0] if len(hits)==1 else "Plusieurs pays",hits[0][1] if len(set(x[1] for x in hits))==1 else "International")
    if re.search(r"\b(africa|afrique)\b",n): return "Afrique","Afrique"
    if re.search(r"\b(europe|emea|eu|worldwide|global|monde entier)\b",n) and re.search(r"\b(remote|home.based|worldwide|teletravail|global)\b",n): return "Télétravail","International"
    return None,None
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"AfricaDataCareers/2.0 public-job-directory","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=22) as response:
        return json.load(response)
TECH=r"\b(data|machine learning|deep learning|artificial intelligence|intelligence artificielle|ai|ml|nlp|llm|bi|business intelligence|analytics|statistic\w*|statistik\w*|analyse de donnees|analyste de donnees|ingenieur donnees|ingenieur de donnees|datenanaly\w*|datenwiss\w*|ki|mlops|computer vision|decision science|quantitative|econometr\w*|bioinformatic\w*|actuari\w*|geospatial|sig|gis|information management|monitoring and evaluation|suivi.evaluation|cyber.?security|cybersecurite|information security|it security|securite informatique|securite des systemes d.information|soc analyst|analyste soc|security analyst|security engineer|ingenieur securite|pentest\w*|siem|security operations|cloud engineer|cloud security|devops|database administrator|administrateur de bases de donnees|etl|data warehouse|data governance|gouvernance des donnees|data quality|qualite des donnees|business analyst|analyste metier|risk analyst|analyste risques?|fraud analyst|analyste fraude|reporting analyst|analyste reporting|power bi|software engineer|software developer|developpeur|ingenieur logiciel|system administrator|administrateur systemes?|network engineer|ingenieur reseaux?)\b"
EARLY=r"\b(intern(?:ship)?s?|stag(?:e|iaire)s?|pfe|graduate|trainee|junior|entry[- ]level|early career|apprentice|fellow(?:ship)?|alternance|praktik\w*|werkstudent\w*|berufseinsteiger\w*|stage|becari\w*|practicas|tirocin\w*|estagi\w*|associate|analyst i|engineer i|assistant)\b"
SENIOR=r"\b(senior|sr\.?|staff|principal|manager|director|lead|head of|expert|phd|doctorat|leiter|experienced|confirmed|confirme)\b"
def row(board,key,company,title,loc,url,description="",dept="",earlyhint="",deadline="",published="",force_country=None):
    if not key or not title or not isinstance(url,str) or not url.startswith("https://"): return
    title=clean(title); loc=clean(loc); description=clean(description)[:6500]
    place,region=geo(loc)
    if not place and force_country: place,region=force_country
    if not place:return
    n=norm(title); t=norm(title+" "+dept); desc=norm(description)
    if not re.search(TECH,t): return
    if re.search(SENIOR,n): return
    explicit=bool(re.search(EARLY,n+" "+norm(earlyhint)))
    low_exp=bool(re.search(r"\b(?:0\s*[-–àto]{1,3}\s*[123]|[12])\s*(?:years?|ans?)\s*(?:of )?(?:experience|d.experience)",desc))
    high_exp=bool(re.search(r"\b(?:[4-9]|\d{2})\+?\s*(?:years?|ans?)\s*(?:of )?(?:experience|d.experience)",desc))
    if not explicit and high_exp and not low_exp:return
    typ="Stage PFE" if "pfe" in n else "Stage" if re.search(r"intern|stag|praktik|becari|practicas|tirocin|estagi",n+" "+norm(earlyhint)) else "Graduate Program" if re.search(r"graduate|trainee",n) else "Recherche" if re.search(r"fellow|research assistant",n) else "Alternance" if re.search(r"alternance|apprentice|werkstudent",n) else "Junior" if explicit or low_exp else "Expérience à vérifier"
    field="Cybersécurité" if re.search(r"\b(cyber.?security|cybersecurite|information security|it security|securite informatique|securite des systemes|soc analyst|analyste soc|security analyst|security engineer|cloud security|pentest\w*|siem|security operations|ingenieur securite)\b",n) else "IA / ML" if re.search(r"\b(ai|ml|nlp|llm|machine learning|deep learning|artificial intelligence|intelligence artificielle|computer vision|mlops)\b",n) else "Data Engineering" if re.search(r"\b(data engineer\w*|ingenieur (?:de )?donnees|etl|data warehouse|database administrator|administrateur de bases de donnees)\b",n) else "Data Science" if re.search(r"\b(data scient\w*|statistic\w*|econometr\w*|decision science|quantitative)\b",n) else "BI / Data Analytics" if re.search(r"\b(bi|business intelligence|power bi|analytics|data analyst|analyste (?:de )?donnees|reporting)\b",n) else "Cloud / DevOps" if re.search(r"\b(cloud|devops)\b",n) else "Informatique / Logiciel" if re.search(r"\b(software|developpeur|ingenieur logiciel|system administrator|administrateur systemes?|network engineer|ingenieur reseaux?)\b",n) else "Data / Analyse métier"
    lang=job_language(title,description)
    if not lang:return
    # Negative language must not be interpreted as sponsorship
    negative=bool(re.search(r"no (visa )?sponsorship|not (?:offer|provide|eligible for) (?:visa )?sponsorship|without sponsorship|must (?:already )?have (?:the )?right to work|must be (?:a )?(?:citizen|resident)|sponsorship (?:is )?not available|not able to sponsor|no visa support|must be authorized to work",desc))
    positive=bool(re.search(r"visa sponsorship (?:available|provided|offered)|we (?:offer|provide) (?:visa|work permit) sponsorship|visa sponsorship and relocation|visa support available|all nationalities (?:are )?welcome|open to all nationalities",desc)) and not negative
    access="local" if negative else "international" if positive else "check"
    eligibility="Restriction locale ou absence de sponsoring indiquée — vérifier le texte" if negative else "Mobilité ou sponsoring mentionné — vérifier les conditions" if positive else "Nationalité, diplôme et permis de travail à vérifier"
    return dict(id=board["provider"]+"-"+board["slug"]+"-"+str(key),company=clean(company),title=title,country=place,region=region,location=loc or place,type=typ,field=field,url=url,source=url,eligibility=eligibility,pay="Non précisée",description=description or "Consulter la fiche officielle pour les missions et les critères",verified=TODAY,published=str(published or "")[:10],deadline=str(deadline or "")[:10],status="Collectée automatiquement",access=access,board=board["company"],language=lang)
def fetch(b):
    p,s,c=b["provider"],b["slug"],b["company"]
    out=[]
    def add(*args,**kw):
        j=row(b,*args,**kw)
        if j:out.append(j)
    if p=="greenhouse":
        for i in get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs?content=true")["jobs"]:
            add(i.get("id"),c,i.get("title"),(i.get("location") or {}).get("name"),i.get("absolute_url"),i.get("content")," ".join(x.get("name","") for x in i.get("departments",[])),published=i.get("first_published"))
    elif p=="lever":
        try:items=get(f"https://api.lever.co/v0/postings/{s}?mode=json")
        except Exception:items=get(f"https://api.eu.lever.co/v0/postings/{s}?mode=json")
        for i in items:
            cats=i.get("categories") or {}
            add(i.get("id"),c,i.get("text")," / ".join(dict.fromkeys([cats.get("location") or "",*(cats.get("allLocations") or [])])),i.get("applyUrl") or i.get("hostedUrl"),i.get("descriptionPlain") or i.get("description")," ".join([cats.get("team") or "",cats.get("department") or ""]),cats.get("commitment") or "")
    elif p=="ashby":
        for i in get(f"https://api.ashbyhq.com/posting-api/job-board/{s}")["jobs"]:
            if i.get("isListed") is False:continue
            add(i.get("id") or i.get("jobUrl"),c,i.get("title"),i.get("location"),i.get("applyUrl") or i.get("jobUrl"),i.get("descriptionPlain") or i.get("descriptionHtml")," ".join([i.get("department") or "",i.get("team") or ""]),i.get("employmentType") or "",published=i.get("publishedAt"))
    elif p=="smartrecruiters":
        # Search public listing pages by discipline; cap each search to limit requests
        for term in ["data","machine learning","artificial intelligence","analytics","statistic","cybersecurity","cybersécurité","information security","business intelligence","data engineer","cloud","devops","analyste","informatique"]:
            for page in range(3):
                u=f"https://api.smartrecruiters.com/v1/companies/{s}/postings?limit=100&offset={page*100}&q="+urllib.parse.quote(term)
                raw=get(u); items=raw["content"]
                for i in items:
                    l=i.get("location") or {}; loc=" / ".join(str(l.get(k) or "") for k in ("city","country"))
                    iso=str(l.get("country") or "").upper()
                    codes={"FR":"France","DE":"Allemagne","BE":"Belgique","NL":"Pays-Bas","ES":"Espagne","PT":"Portugal","IT":"Italie","CH":"Suisse","AT":"Autriche","PL":"Pologne","CZ":"Tchéquie","DK":"Danemark","SE":"Suède","NO":"Norvège","FI":"Finlande","LU":"Luxembourg","CM":"Cameroun","MA":"Maroc","TN":"Tunisie","ZA":"Afrique du Sud","KE":"Kenya","NG":"Nigeria","EG":"Égypte","CI":"Côte d’Ivoire","SN":"Sénégal","BJ":"Bénin","CG":"Congo","CD":"RDC","BF":"Burkina Faso","TG":"Togo","GH":"Ghana","BW":"Botswana","RW":"Rwanda","UG":"Ouganda","TZ":"Tanzanie","ZM":"Zambie","GA":"Gabon","ML":"Mali","NE":"Niger","GN":"Guinée","TD":"Tchad","MG":"Madagascar","ET":"Éthiopie","AO":"Angola","MZ":"Mozambique","NA":"Namibie","ZW":"Zimbabwe","RO":"Roumanie","BG":"Bulgarie","HU":"Hongrie","GR":"Grèce","HR":"Croatie","SI":"Slovénie","SK":"Slovaquie","EE":"Estonie","LV":"Lettonie","LT":"Lituanie","MT":"Malte","IS":"Islande","LI":"Liechtenstein"}
                    fallback=next(((x[0],x[3]) for x in C["countries"] if x[0]==codes.get(iso)),None)
                    slug=i.get("id")
                    if not re.search(TECH,norm(i.get("name"))):continue
                    if re.search(SENIOR,norm(i.get("name"))):continue
                    if not geo(loc)[0] and not fallback:continue
                    detail=get(f"https://api.smartrecruiters.com/v1/companies/{s}/postings/{slug}")
                    ad=detail.get("jobAd") or {}; sections=ad.get("sections") or {}
                    desc=" ".join(str(v.get("text") or "") for v in sections.values() if isinstance(v,dict))
                    add(slug,c,i.get("name"),loc,detail.get("applyUrl") or f"https://jobs.smartrecruiters.com/{s}/{slug}",description=desc,earlyhint=" ".join(str((i.get(k) or {}).get("label") or "") for k in ("experienceLevel","typeOfEmployment")),published=i.get("releasedDate"),force_country=fallback)
                if len(items)<100:break
    elif p=="agl_rss":
        # Official employer-published RSS feed, no private API or access bypass.
        req=urllib.request.Request("https://acareerbyagl.talent-soft.com/handlers/offerRss.ashx?LCID=1036",headers={"User-Agent":"AfricaDataCareers/2.0 public RSS reader","Accept":"application/rss+xml, application/xml, text/xml"})
        with urllib.request.urlopen(req,timeout=25) as response:
            xml=ET.fromstring(response.read())
        for i in xml.findall(".//item"):
            title=clean(i.findtext("title"));url=i.findtext("link") or ""
            desc=clean(i.findtext("description"))
            if not title or not re.search(TECH,norm(title)):continue
            loc=" / ".join(clean(x.text) for x in i if x.tag.split("}")[-1].lower() in ("location","country","city","category","localisation") and x.text)
            if not geo(loc)[0]:
                # Prefer explicit location fields or title, not company-wide regional mentions.
                loc=title if geo(title)[0] else ""
            if not loc:
                m=re.search(r"(?:localisation(?: du poste)?|lieu de travail|pays|location)\s*[:–-]\s*([^;|]{2,75})",desc,re.I)
                if m:loc=m.group(1)
            if not geo(loc)[0]:continue
            date=""
            try:date=parsedate_to_datetime(i.findtext("pubDate")).date().isoformat()
            except (TypeError,ValueError):pass
            add(i.findtext("guid") or url,c,title,loc,url,desc,published=date)
    elif p=="arbeitnow":
        for page in range(1,5):
            raw=get("https://www.arbeitnow.com/api/job-board-api?page="+str(page))
            for i in raw["data"]:
                add(i.get("slug"),i.get("company_name"),i.get("title"),i.get("location"),i.get("url"),i.get("description")," ".join(i.get("tags") or [])," ".join(i.get("job_types") or []),force_country=("Allemagne","Schengen") if not i.get("location") and not i.get("remote") else None)
            if not (raw.get("links") or {}).get("next"):break
    elif p=="adzuna":
        # Credentialed integration; one query per enabled country, subject to API quota
        for code,fr in {"fr":"France","de":"Allemagne","nl":"Pays-Bas","be":"Belgique","at":"Autriche","ch":"Suisse","it":"Italie","es":"Espagne","pl":"Pologne","za":"Afrique du Sud"}.items():
            region="Afrique" if code=="za" else "Schengen"
            for term in ["data scientist","data analyst","machine learning","data engineer","artificial intelligence","cybersecurity","business intelligence","security analyst"]:
                params=urllib.parse.urlencode(dict(app_id=os.environ["ADZUNA_APP_ID"],app_key=os.environ["ADZUNA_APP_KEY"],what=term,results_per_page=50,max_days_old=30))
                raw=get(f"https://api.adzuna.com/v1/api/jobs/{code}/search/1?"+params)
                for i in raw["results"]:
                    add(i.get("id"),(i.get("company") or {}).get("display_name") or "Employeur non précisé",i.get("title"),(i.get("location") or {}).get("display_name") or fr,i.get("redirect_url"),i.get("description"),published=i.get("created"),force_country=(fr,region))
    elif p=="reliefweb":
        params=urllib.parse.urlencode({"appname":os.environ["RELIEFWEB_APPNAME"],"limit":1000,"preset":"latest","profile":"full"})
        raw=get("https://api.reliefweb.int/v2/jobs?"+params)
        for i in raw["data"]:
            f=i["fields"];loc=" / ".join(x.get("name","") for x in f.get("country",[]));co=" / ".join(x.get("name","") for x in f.get("source",[]))
            add(i.get("id"),co or "Organisation humanitaire",f.get("title"),loc,f.get("url") or f.get("url_alias"),f.get("body"),earlyhint=" ".join(x.get("name","") for x in f.get("career_categories",[])),deadline=(f.get("date") or {}).get("closing"),published=(f.get("date") or {}).get("created"))
    else:raise ValueError("Unknown provider")
    return out
def main():
    old=D.get("jobs",[]); rows=[j for j in old if j.get("status")!="Collectée automatiquement"];report=[]
    boards=C["boards"][:]
    boards.append(dict(company="AGL Africa Global Logistics",provider="agl_rss",slug="official-rss"))
    for b in C.get("optional",[]):
        if all(os.environ.get(k) for k in b["keys"]):boards.append(b)
        else:report.append(dict(company=b["company"],ok=None,count=0,state="Accès API requis"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        futures={pool.submit(fetch,b):b for b in boards}
        for f in concurrent.futures.as_completed(futures):
            b=futures[f]; c=b["company"]
            try:
                jobs=f.result(); ok=True
            except Exception as e:
                print(c,"ERROR",type(e).__name__);jobs=[j for j in old if j.get("board")==c];ok=False
            rows.extend(jobs);report.append(dict(company=c,ok=ok,count=len(jobs)))
    unique={};seen=set()
    for j in sorted(rows,key=lambda x:x.get("status")!="Collectée automatiquement"):
        for k in ("title","company","location","description","eligibility"):
            j[k]=clean(j.get(k))
        lang=job_language(j.get("title",""),j.get("description",""))
        if not lang:continue
        j["language"]=lang
        url=j["url"].split("#")[0].rstrip("/")
        key=(norm(j["company"]),norm(j["title"]),norm(j["location"]))
        if url in unique or key in seen:continue
        if j.get("deadline") and j["deadline"]<TODAY:continue
        unique[url]=j;seen.add(key)
    D.update(jobs=sorted(unique.values(),key=lambda j:j["id"]),report=sorted(report,key=lambda r:r["company"]),lastRun=TODAY,lastRunAt=NOW.isoformat(),watch=C["watch"],boards=boards)
    P.write_text(json.dumps(D,ensure_ascii=False,indent=2)+"\n")
    print("Successful sources",sum(x["ok"] is True for x in report),"listings",len(unique),"configured",len(boards))
if __name__=="__main__":main()
