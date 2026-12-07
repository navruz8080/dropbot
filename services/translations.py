import json, os
with open(os.path.join("data","translations.json"),"r",encoding="utf-8") as f:
    translations = json.load(f)
