"""Generate country and region catalogs for the static Pages deployment."""
from collections import defaultdict
from datetime import datetime, timezone, date
from pathlib import Path
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

def build(docs=DOCS, today=None):
    today = today or datetime.now(timezone.utc).date()
    data = json.loads((docs / "jobs.json").read_text(encoding="utf-8"))
    jobs = list(data["jobs"])
    def url_key(job):
        return str(job.get("url", "")).split("#", 1)[0].rstrip("/")
    seen = {url_key(j) for j in jobs}
    extra = docs / "africa-selection.json"
    if extra.exists():
        for j in json.loads(extra.read_text(encoding="utf-8")):
            key = url_key(j)
            if key not in seen:
                jobs.append(j)
                seen.add(key)
    def fresh(j):
        try:
            if j.get("deadline") and j["deadline"] < today.isoformat():
                return False
            age = (today - date.fromisoformat(j.get("verified", ""))).days
            return age <= (7 if j.get("status") == "Collectée automatiquement" else 30)
        except (ValueError, TypeError):
            return False
    def encoded(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    out = docs / "catalog"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    def write(name, obj):
        payload = encoded(obj)
        digest = hashlib.sha256(payload).hexdigest()[:16]
        filename = f"{name}-{digest}.json"
        (out / filename).write_bytes(payload)
        return filename
    countries = defaultdict(list)
    regions = defaultdict(list)
    priority = {"Bénin","Congo","RDC","Côte d’Ivoire","Sénégal","Burkina Faso","Togo","Ghana","Nigeria","Afrique du Sud","Botswana","Kenya","Rwanda","Gabon","Mali","Guinée","Niger","Tchad","Cameroun"}
    for job in jobs:
        countries[job.get("country") or "Non précisé"].append(job)
        region = job.get("region")
        if region in ("Afrique", "Schengen", "International"):
            regions[region].append(job)
        if region != "Afrique" and job.get("country") in priority:
            regions["Afrique"].append(job)
    by_country = {}
    counts = {}
    for i, country in enumerate(sorted(countries)):
        group = countries[country]
        by_country[country] = write(f"country-{i}", group)
        counts[country] = sum(map(fresh, group))
    by_region = {region: write(f"region-{i}", regions[region]) for i, region in enumerate(sorted(regions))}
    active = [j for j in jobs if fresh(j)]
    manifest = {
        "schema": 1,
        "asOf": today.isoformat(),
        "all": write("all", jobs),
        "countries": by_country,
        "regions": by_region,
        "counts": counts,
        "total": len(active),
        "zones": len({j.get("country") for j in active}),
        "filters": {k: sorted({j[k] for j in jobs if isinstance(j.get(k), str) and j[k]}) for k in ("country", "type", "field")},
        "metadata": {k: v for k, v in data.items() if k != "jobs"},
    }
    (out / "index.json").write_bytes(encoded(manifest))
    reconstructed = []
    for country, filename in by_country.items():
        group = json.loads((out / filename).read_bytes())
        assert all((j.get("country") or "Non précisé") == country for j in group)
        reconstructed.extend(group)
    assert sorted(map(encoded, reconstructed)) == sorted(map(encoded, jobs))
    assert json.loads((out / manifest["all"]).read_bytes()) == jobs
    cm = by_country.get("Cameroun")
    print(f"Catalog: {len(jobs)} offers, {len(countries)} countries; manifest {(out/'index.json').stat().st_size} bytes, Cameroon {(out/cm).stat().st_size if cm else 0} bytes, full {(out/manifest['all']).stat().st_size} bytes")
    return manifest

if __name__ == "__main__":
    build()
