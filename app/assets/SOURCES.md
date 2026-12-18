# District boundary data

- **Dataset:** Pre-merger Ho Chi Minh City district boundaries (22 districts/city).
- **Pinned source revision:** `nguyencaonhan271201/tphcm_district_boundaries`, commit `b2389bcfbfdee3244acefd9a02d79f54a55a2a1d`.
- **Exact download URL:** <https://raw.githubusercontent.com/nguyencaonhan271201/tphcm_district_boundaries/b2389bcfbfdee3244acefd9a02d79f54a55a2a1d/hcm.geojson>
- **Fetch date:** 2026-12-18.
- **Repository license:** MIT, copyright (c) 2021 Nguyễn Cao Nhân. The repository README says its shapes were gathered from OpenStreetMap and PolygonCreation; OpenStreetMap data is available under the Open Database License (ODbL) 1.0 and requires attribution to OpenStreetMap contributors at <https://www.openstreetmap.org/copyright>.
- **Local processing:** Each source feature was a `GeometryCollection` containing one `MultiPolygon`. The local copy promotes that exact `MultiPolygon` geometry to the feature level; coordinates were not changed or invented. `GEOJSON_NAME_TO_DISTRICT` in `app/dashboard.py` explicitly maps each of the 22 source `name` properties to its cleaned-dataset `quan_huyen` label; `DISTRICT_KEY_NORMALIZATION` also retains aliases for alternate sources.
- **Validation:** 22 features; Polygon/MultiPolygon geometries; WGS84 bounds `[106.3567158, 10.3761721, 107.0276711, 11.1595357]`; all 22 non-`Khác` labels from the cleaned dataset match.

The MIT license notice supplied by the source repository:

> MIT License
>
> Copyright (c) 2021 Nguyễn Cao Nhân
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in
> all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.
