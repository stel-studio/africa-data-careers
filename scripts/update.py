import concurrent.futures, datetime, json, pathlib, re, urllib.request, unicodedata
P=pathlib.Path(__file__).resolve().parents[1]/"docs/jobs.json"
D=json.loads(P.read_text())
TODAY=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD",str(s or "").lower()) if not unicodedata.combining(c))
GEO={"Cameroun":"cameroon|cameroun|douala|yaounde","Maroc":"morocco|maroc|casablanca|rabat","Tunisie":"tunisia|tunisie|tunis|sfax","Kenya":"kenya|nairobi|mombasa","Rwanda":"rwanda|kigali","Nigeria":"nigeria|lagos|abuja","Afrique du Sud":"south africa|afrique du sud|cape town|johannesburg|pretoria|durban","Ghana":"ghana|accra","Sénégal":"senegal|dakar","Côte d’Ivoire":"ivory coast|cote d.ivoire|abidjan","Égypte":"egypt|egypte|cairo|alexandria","Éthiopie":"ethiopia|ethiopie|addis ababa","Ouganda":"uganda|ouganda|kampala","Tanzanie":"tanzania|tanzanie|dar es salaam","Algérie":"algeria|algerie|algiers","Bénin":"benin|cotonou","Togo":"togo|lome","RDC":"drc|congo|kinshasa","Gabon":"gabon|libreville","Maurice":"mauritius|maurice","Afrique (autre)":"botswana|zambia|zimbabwe|malawi|mozambique|angola|namibia|madagascar|burkina faso|mali|niger|chad|sudan|libya|liberia|sierra leone|guinea|gambia|somalia|eritrea|djibouti|mauritania|burundi|lesotho|eswatini|seychelles|comoros|cape verde|sao tome|central african republic"}
def country(location):
    loc=norm(location)
    matches=[k for k,v in GEO.items() if re.search(r"\b(?:"+v+r")\b",loc)]
    if matches: return matches[0] if len(matches)==1 else "Plusieurs pays"
    if re.search(r"\b(africa|afrique)\b",loc): return "Afrique"
    if re.search(r"\b(worldwide|global|emea|monde entier)\b",loc) and re.search(r"\b(remote|home.based|worldwide|teletravail)\b",loc): return "Télétravail"
def fetch(b):
    p,s,c=b["provider"],b["slug"],b["company"]
    url={"greenhouse":f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs","lever":f"https://api.lever.co/v0/postings/{s}?mode=json","ashby":f"https://api.ashbyhq.com/posting-api/job-board/{s}"}[p]
    req=urllib.request.Request(url,headers={"User-Agent":"AfricaDataCareers/1.0","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=25) as response: raw=json.load(response)
    items=raw if p=="lever" else raw["jobs"]
    if not isinstance(items,list): raise ValueError("Invalid job list")
    result=[]
    for i in items:
        if p=="greenhouse":
            title=i.get("title",""); loc=(i.get("location") or {}).get("name",""); link=i.get("absolute_url"); key=i.get("id"); dept=""
        elif p=="lever":
            cats=i.get("categories") or {}; title=i.get("text",""); loc=" / ".join(dict.fromkeys([cats.get("location") or "",*(cats.get("allLocations") or [])])).strip(" /"); link=i.get("applyUrl") or i.get("hostedUrl"); key=i.get("id"); dept=" ".join([cats.get("team") or "",cats.get("department") or ""])
        else:
            title=i.get("title",""); loc=i.get("location") or ""; link=i.get("applyUrl") or i.get("jobUrl"); key=i.get("id") or i.get("jobUrl"); dept=" ".join([i.get("department") or "",i.get("team") or ""])
        n=norm(title); place=country(loc)
        if not place or not key or not link or not link.startswith("https://"): continue
        if not re.search(r"\b(intern(?:ship)?s?|stag(?:e|iaire)s?|pfe|graduate|trainee|junior|entry[- ]level|early career|apprentice|fellow(?:ship)?|alternance)\b",n): continue
        if re.search(r"\b(senior|staff|principal|manager|director|lead|head of|expert|phd|doctorat)\b",n): continue
        if not re.search(r"\b(data|machine learning|deep learning|artificial intelligence|intelligence artificielle|ai|ml|nlp|llm|business intelligence|statistic\w*|analyste de donnees)\b",n+" "+norm(dept)): continue
        typ="Stage PFE" if "pfe" in n else "Stage" if re.search(r"intern|stag",n) else "Graduate Program" if re.search(r"graduate|trainee",n) else "Recherche" if "fellow" in n else "Junior"
        field="IA / ML" if re.search(r"\b(ai|ml|nlp|llm|machine learning|deep learning|artificial intelligence|intelligence artificielle)\b",n) else "Data Engineering" if "engineer" in n else "Data Science" if "scientist" in n or "science" in n else "Data / Digital"
        result.append(dict(id=p+"-"+s+"-"+str(key),company=c,title=title,country=place,location=loc,type=typ,field=field,url=link,source=link,eligibility="Nationalité, diplôme et autorisation de travail à vérifier.",pay="Non précisée",description="Offre repérée sur le portail de recrutement de l’employeur.",verified=TODAY,deadline="",status="Collectée automatiquement",access="check",board=c))
    return result
def main():
    old=D["jobs"]; rows=[j for j in old if j.get("status")!="Collectée automatiquement"]; report=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        futures={pool.submit(fetch,b):b for b in D["boards"]}
        for f in concurrent.futures.as_completed(futures):
            b=futures[f]; c=b["company"]
            try:
                jobs=f.result(); ok=True
            except Exception as e:
                print(c,"ERROR",str(e)); jobs=[j for j in old if j.get("board")==c]; ok=False
            rows.extend(jobs); report.append(dict(company=c,ok=ok,count=len(jobs)))
    unique={}
    for j in rows: unique[j["url"]]=j
    D.update(jobs=sorted(unique.values(),key=lambda j:j["id"]),report=sorted(report,key=lambda r:r["company"]),lastRun=TODAY)
    P.write_text(json.dumps(D,ensure_ascii=False,indent=2)+"\n")
    print("Sources:",report)
if __name__=="__main__": main()
