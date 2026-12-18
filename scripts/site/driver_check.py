"""Build data/driver-check.json from the raw llama-bench files in data/driver-check/ (nothing typed)."""
import json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = os.path.join(ROOT, "data", "driver-check")
out = {"about": "Driver check run 2026-12-18: llama.cpp 7cf1c54 built inside two containers on the N5 MAX, same host, one run each, model loaded with mmap, nogttspill unset. Figures are read from the raw llama-bench files in data/driver-check/.",
       "arms": {}, "results": []}
for a in "AB":
    arm = json.load(open(os.path.join(D, f"{a}-arm.json")))
    out["arms"][a] = {"os": arm["os"].replace(" (Container Image)", ""), "mesa": arm["mesa"].split("mesa-vulkan-drivers-")[1].rsplit(".x86_64", 1)[0],
                      "glslc": arm["glslc"].split("shaderc ")[1].split("spirv-tools")[0].strip().split(" ")[0]}
    for m in ("20b", "120b"):
        rec = {"id": f"{a}-{m}", "arm": a, "model": f"gpt-oss-{m}"}
        for r in json.load(open(os.path.join(D, f"{a}-{m}-main.json"))):
            k = "pp512" if r["n_prompt"] == 512 else "tg128"
            rec[k], rec[k + "_sd"] = r["avg_ts"], r["stddev_ts"]
        out["results"].append(rec)
json.dump(out, open(os.path.join(ROOT, "data", "driver-check.json"), "w"), indent=1)
print(json.dumps(out["arms"]))
