# one-off: split data.js at GEOEND
import pathlib

root = pathlib.Path(__file__).resolve().parent.parent
src = root / "outputs/run_20260204_172049/web-visualization/src"
data_js = src / "data.js"
t = data_js.read_text(encoding="utf-8")
marker = "GEO_SPLIT"
i = t.index(marker)
geo = t[:i].rstrip()
rest = t[i + len(marker) :].lstrip()
geo_path = src / "geoAndParams.js"
geo_path.write_text(geo + "\n", encoding="utf-8")
header = """import { farms, turbines } from './generatedData'

export { farms, turbines } from './generatedData'
export { substations, changzhiGeoJSON, editedGeoJSON, mapBounds, experimentParams } from './geoAndParams'

"""
data_js.write_text(header + rest, encoding="utf-8")
print("ok", geo_path.stat().st_size, len(rest))
