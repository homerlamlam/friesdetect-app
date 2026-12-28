"""Refresh read-only demo results from bundled artwork. Never open a user database."""
import json

import cloud
import storage as db
import vision


def build():
    results = {"cloud": {}, "local": {}}
    for name, path in db.EXAMPLES.items():
        data = path.read_bytes()
        width, height, fries, _, _ = cloud.analyse(data)
        photo = db.open_photo(data)
        for mode, w, h, raw in (("cloud", width, height, fries),
                                ("local", *photo.size, json.dumps(vision.analyse(photo)))):
            result = db.describe(dict(example=name, width=w, height=h, fries=raw))
            for fry in result["fries"]:
                fry["id"] = f"{name}-{fry['number']}"
            results[mode][name] = result
            print(mode, name, result["score"], flush=True)
    for mode, items in results.items():
        path = db.BASE / "src" / f"gallery-{mode}.json"
        path.write_text(json.dumps(items, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
